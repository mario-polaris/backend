"""Auth middleware — validates JWT tokens via gRPC call to auth service."""

import logging
from dataclasses import dataclass

import grpc
from grpc import aio
from fastapi import Request, HTTPException, status

from gateway.app.config import settings

logger = logging.getLogger(__name__)

# Proto stubs (generated at build time, same proto as auth service)
from gateway.app import auth_pb2, auth_pb2_grpc

# Paths that don't require authentication
PUBLIC_PATHS = {
    "/health",
    "/auth/register",
    "/auth/login",
    "/auth/refresh",
    "/docs",
    "/openapi.json",
}


@dataclass
class AuthContext:
    user_id: str
    email: str
    role: str


_channel: aio.Channel | None = None
_stub: auth_pb2_grpc.AuthServiceStub | None = None


async def get_auth_stub() -> auth_pb2_grpc.AuthServiceStub:
    global _channel, _stub
    if _stub is None:
        target = f"{settings.auth_grpc_host}:{settings.auth_grpc_port}"
        _channel = aio.insecure_channel(target)
        _stub = auth_pb2_grpc.AuthServiceStub(_channel)
    return _stub


async def close_auth_channel():
    global _channel, _stub
    if _channel:
        await _channel.close()
        _channel = None
        _stub = None


async def authenticate_request(request: Request) -> AuthContext | None:
    """Validate the request's auth token via gRPC. Returns None for public paths."""
    path = request.url.path

    if path in PUBLIC_PATHS or path.startswith("/docs") or path.startswith("/openapi"):
        return None

    auth_header = request.headers.get("authorization", "")
    if not auth_header.startswith("Bearer "):
        # Check for API key
        api_key = request.headers.get("x-api-key")
        if not api_key:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Missing authorization header",
            )
        # API key auth is handled by individual services
        return None

    token = auth_header.removeprefix("Bearer ")

    try:
        stub = await get_auth_stub()
        response = await stub.ValidateToken(
            auth_pb2.ValidateTokenRequest(token=token),
            timeout=5,
        )
    except grpc.aio.AioRpcError as e:
        logger.error("Auth gRPC call failed: %s", e)
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Authentication service unavailable",
        )

    if not response.valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token",
        )

    return AuthContext(
        user_id=response.user_id,
        email=response.email,
        role=response.role,
    )
