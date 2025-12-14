"""RabbitMQ consumer for processing file.uploaded events."""

import asyncio
import json
import logging

import aio_pika

from services.processing.app.config import settings
from services.processing.app.pipeline.runner import create_job, run_pipeline
from shared.database import create_db_engine, create_session_factory
from shared.events import (
    FileUploadedEvent, FileProcessedEvent, FileFailedEvent,
    QUEUE_PROCESSING, ROUTING_FILE_PROCESSED, ROUTING_FILE_FAILED,
)
from shared.messaging import get_connection, setup_exchanges_and_queues, publish_event

logger = logging.getLogger(__name__)


async def start_consumer():
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    connection = await get_connection(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=5)
    await setup_exchanges_and_queues(channel)

    queue = await channel.get_queue(QUEUE_PROCESSING)

    async def on_message(message: aio_pika.IncomingMessage):
        async with message.process(requeue=True):
            try:
                event = FileUploadedEvent.from_json(message.body)
                logger.info("Processing file %s for user %s", event.file_id, event.user_id)

                async with session_factory() as session:
                    job = await create_job(session, event.file_id, event.user_id)
                    job = await run_pipeline(
                        session, job, event.storage_key, event.content_type,
                    )

                    if job.status == "completed":
                        done_event = FileProcessedEvent.create(
                            user_id=event.user_id,
                            file_id=event.file_id,
                            job_id=str(job.id),
                            results=job.results or {},
                        )
                        await publish_event(channel, ROUTING_FILE_PROCESSED, done_event.to_json())
                    else:
                        # Check retry count
                        if job.retry_count < settings.max_retries:
                            job.retry_count += 1
                            await session.commit()
                            raise Exception(f"Processing failed, retry {job.retry_count}/{settings.max_retries}")

                        fail_event = FileFailedEvent.create(
                            user_id=event.user_id,
                            file_id=event.file_id,
                            job_id=str(job.id),
                            error=job.error_message or "Unknown error",
                        )
                        await publish_event(channel, ROUTING_FILE_FAILED, fail_event.to_json())

            except Exception as e:
                logger.error("Error processing message: %s", e)
                raise  # Will trigger requeue/DLQ

    await queue.consume(on_message)
    logger.info("Processing consumer started, waiting for messages...")

    try:
        await asyncio.Future()  # run forever
    finally:
        await connection.close()
