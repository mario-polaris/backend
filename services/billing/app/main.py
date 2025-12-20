"""Billing service entrypoint."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from services.billing.app.config import settings
from services.billing.app.api.routes import router
from services.billing.app.services.consumer import start_consumer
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

    consumer_task = asyncio.create_task(start_consumer())
    logger.info("Billing service started")

    yield

    consumer_task.cancel()
    logger.info("Billing service stopped")


app = FastAPI(
    title="FileForge Billing Service",
    version="1.0.0",
    lifespan=lifespan,
)

setup_tracing("billing-service", settings.jaeger_endpoint)
instrument_fastapi(app)

app.include_router(router)


@app.get("/health")
async def health():
    return {"status": "healthy", "service": "billing"}
