"""RabbitMQ consumer for billing events (file.uploaded, file.processed)."""

import asyncio
import json
import logging

import aio_pika

from services.billing.app.config import settings
from services.billing.app.services.billing_service import record_upload, record_processing
from shared.database import create_db_engine, create_session_factory
from shared.events import QUEUE_BILLING
from shared.messaging import get_connection, setup_exchanges_and_queues

logger = logging.getLogger(__name__)


async def start_consumer():
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    connection = await get_connection(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=20)
    await setup_exchanges_and_queues(channel)

    queue = await channel.get_queue(QUEUE_BILLING)

    async def on_message(message: aio_pika.IncomingMessage):
        async with message.process():
            try:
                data = json.loads(message.body)
                event_type = data.get("event_type", "")
                user_id = data.get("user_id", "")

                if not user_id:
                    logger.warning("Billing event missing user_id: %s", data)
                    return

                async with session_factory() as session:
                    if event_type == "file.uploaded":
                        await record_upload(
                            session,
                            user_id=user_id,
                            file_id=data.get("file_id", ""),
                            size_bytes=data.get("size_bytes", 0),
                        )
                    elif event_type == "file.processed":
                        await record_processing(
                            session,
                            user_id=user_id,
                            file_id=data.get("file_id", ""),
                            job_id=data.get("job_id", ""),
                        )
                    else:
                        logger.debug("Ignoring event type: %s", event_type)

            except Exception as e:
                logger.error("Error processing billing event: %s", e)

    await queue.consume(on_message)
    logger.info("Billing consumer started, waiting for messages...")

    try:
        await asyncio.Future()
    finally:
        await connection.close()
