"""API Gateway — single entry point for all client requests."""

import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from gateway.app.config import settings
from gateway.app.middleware.auth import authenticate_request, close_auth_channel
from gateway.app.middleware.rate_limiter import check_rate_limit, close_redis
from gateway.app.routes.proxy import router, close_client, circuits
from shared.tracing import setup_tracing, instrument_fastapi

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Gateway starting")
    yield
    await close_auth_channel()
    await close_redis()
    await close_client()
    logger.info("Gateway stopped")


app = FastAPI(
    title="FileForge API Gateway",
    version="1.0.0",
    lifespan=lifespan,
)

setup_tracing("api-gateway", settings.jaeger_endpoint)
instrument_fastapi(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def gateway_middleware(request: Request, call_next):
    # Skip middleware for health/docs
    if request.url.path in ("/health", "/docs", "/openapi.json", "/favicon.ico"):
        return await call_next(request)

    # Authenticate
    auth_context = await authenticate_request(request)
    request.state.auth_context = auth_context

    # Rate limit
    user_id = auth_context.user_id if auth_context else None
    await check_rate_limit(request, user_id)

    # Forward
    response: Response = await call_next(request)

    # Add rate limit headers
    if hasattr(request.state, "rate_limit_remaining"):
        response.headers["X-RateLimit-Limit"] = str(request.state.rate_limit_limit)
        response.headers["X-RateLimit-Remaining"] = str(request.state.rate_limit_remaining)

    return response


@app.get("/health")
async def health():
    circuit_status = {name: cb.status for name, cb in circuits.items()}
    return {"status": "healthy", "service": "gateway", "circuits": circuit_status}


app.include_router(router)
