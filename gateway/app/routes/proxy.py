"""Reverse proxy routes — forwards requests to downstream services."""

import logging

import httpx
from fastapi import APIRouter, Request, Response, HTTPException, status

from gateway.app.config import settings
from gateway.app.middleware.circuit_breaker import CircuitBreaker, CircuitOpenError

logger = logging.getLogger(__name__)

router = APIRouter()

# HTTP client shared across requests
_client: httpx.AsyncClient | None = None

# Circuit breakers per service
circuits = {
    "auth": CircuitBreaker("auth"),
    "upload": CircuitBreaker("upload"),
    "processing": CircuitBreaker("processing"),
    "notification": CircuitBreaker("notification"),
    "billing": CircuitBreaker("billing"),
}

SERVICE_MAP = {
    "auth": settings.upload_service_url,  # will be corrected below
    "upload": settings.upload_service_url,
    "files": settings.upload_service_url,
    "processing": settings.processing_service_url,
    "jobs": settings.processing_service_url,
    "notification": settings.notification_service_url,
    "notifications": settings.notification_service_url,
    "webhooks": settings.notification_service_url,
    "billing": settings.billing_service_url,
    "usage": settings.billing_service_url,
}

# Auth routes go directly to auth service (not via map since it has special handling)
AUTH_SERVICE_URL = f"http://{settings.auth_grpc_host}:8001"


async def get_client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(timeout=30.0)
    return _client


async def close_client():
    global _client
    if _client:
        await _client.aclose()
        _client = None


def resolve_service(path: str) -> tuple[str, str, str]:
    """Resolve a request path to (service_url, circuit_name, downstream_path)."""
    parts = path.strip("/").split("/", 1)
    prefix = parts[0] if parts else ""
    rest = f"/{parts[1]}" if len(parts) > 1 else "/"

    if prefix == "auth":
        return AUTH_SERVICE_URL, "auth", f"/auth{rest}" if rest != "/" else "/auth"

    if prefix in SERVICE_MAP:
        circuit_name = prefix
        if prefix in ("files",):
            circuit_name = "upload"
        elif prefix in ("jobs",):
            circuit_name = "processing"
        elif prefix in ("notifications", "webhooks"):
            circuit_name = "notification"
        elif prefix in ("usage",):
            circuit_name = "billing"
        return SERVICE_MAP[prefix], circuit_name, path

    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Unknown service route")


async def proxy_request(request: Request, service_url: str, circuit_name: str, path: str) -> Response:
    client = await get_client()
    circuit = circuits.get(circuit_name, circuits.get("upload"))

    url = f"{service_url}{path}"
    headers = dict(request.headers)
    headers.pop("host", None)

    # Forward user context from auth middleware
    if hasattr(request.state, "auth_context") and request.state.auth_context:
        ctx = request.state.auth_context
        headers["x-user-id"] = ctx.user_id
        headers["x-user-email"] = ctx.email
        headers["x-user-role"] = ctx.role

    body = await request.body()

    async def do_request():
        return await client.request(
            method=request.method,
            url=url,
            headers=headers,
            content=body,
            params=dict(request.query_params),
        )

    try:
        resp = await circuit.call(do_request)
    except CircuitOpenError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Service {circuit_name} is temporarily unavailable",
        )
    except httpx.RequestError as e:
        logger.error("Proxy request failed: %s %s -> %s", request.method, path, e)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Upstream service unavailable",
        )

    # Forward response headers, excluding hop-by-hop
    excluded = {"transfer-encoding", "content-encoding", "content-length"}
    resp_headers = {k: v for k, v in resp.headers.items() if k.lower() not in excluded}

    return Response(
        content=resp.content,
        status_code=resp.status_code,
        headers=resp_headers,
        media_type=resp.headers.get("content-type"),
    )


@router.api_route("/{path:path}", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
async def gateway_proxy(request: Request, path: str):
    full_path = f"/{path}"
    service_url, circuit_name, downstream_path = resolve_service(full_path)
    return await proxy_request(request, service_url, circuit_name, downstream_path)
