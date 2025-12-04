"""Auth service entrypoint — runs both HTTP (FastAPI) and gRPC servers."""

import asyncio
import logging

from fastapi import FastAPI
from contextlib import asynccontextmanager

from services.auth.app.config import settings
from services.auth.app.api.routes import router
from services.auth.app.grpc_server.server import serve as grpc_serve
from shared.database import Base, create_db_engine
from shared.tracing import setup_tracing, instrument_fastapi

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)

grpc_server = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    global grpc_server

    # Create tables (in prod, use alembic migrate instead)
    engine = create_db_engine(settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()

    # Start gRPC server
    grpc_server = await grpc_serve(settings.grpc_port)
    logger.info("Auth service started (HTTP:%d, gRPC:%d)", settings.http_port, settings.grpc_port)

    yield

    # Shutdown
    if grpc_server:
        await grpc_server.stop(grace=5)
    logger.info("Auth service stopped")


app = FastAPI(
    title="FileForge Auth Service",
    version="1.0.0",
    lifespan=lifespan,
)

setup_tracing("auth-service", settings.jaeger_endpoint)
instrument_fastapi(app)

app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "auth"}
