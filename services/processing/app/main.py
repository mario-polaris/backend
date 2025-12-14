"""Processing service entrypoint — runs HTTP API and message consumer."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from services.processing.app.config import settings
from services.processing.app.api.routes import router
from services.processing.app.services.consumer import start_consumer
from shared.database import Base, create_db_engine
from shared.tracing import setup_tracing, instrument_fastapi

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(name)s %(levelname)s %(message)s")
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    engine = create_db_engine(settings.database_url)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await engine.dispose()

    # Start the RabbitMQ consumer in background
    consumer_task = asyncio.create_task(start_consumer())
    logger.info("Processing service started")
    yield
    consumer_task.cancel()
    logger.info("Processing service stopped")


app = FastAPI(
    title="FileForge Processing Service",
    version="1.0.0",
    lifespan=lifespan,
)

setup_tracing("processing-service", settings.jaeger_endpoint)
instrument_fastapi(app)

app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "processing"}
