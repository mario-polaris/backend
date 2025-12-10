"""Publishes file events to RabbitMQ."""

import logging

import aio_pika

from services.upload.app.config import settings
from services.upload.app.models.file import File
from shared.events import FileUploadedEvent, ROUTING_FILE_UPLOADED
from shared.messaging import get_connection, setup_exchanges_and_queues, publish_event

logger = logging.getLogger(__name__)

_connection: aio_pika.RobustConnection | None = None
_channel: aio_pika.Channel | None = None


async def _ensure_connection():
    global _connection, _channel
    if _connection is None or _connection.is_closed:
        _connection = await get_connection(settings.rabbitmq_url)
        _channel = await _connection.channel()
        await setup_exchanges_and_queues(_channel)


async def publish_file_uploaded(file_record: File, user_id: str):
    try:
        await _ensure_connection()
        event = FileUploadedEvent.create(
            user_id=user_id,
            file_id=str(file_record.id),
            filename=file_record.filename,
            content_type=file_record.content_type,
            size_bytes=file_record.size_bytes,
            storage_key=file_record.storage_key,
        )
        await publish_event(_channel, ROUTING_FILE_UPLOADED, event.to_json())
        logger.info("Published file.uploaded event for file %s", file_record.id)
    except Exception as e:
        logger.error("Failed to publish file.uploaded event: %s", e)
        # Don't fail the upload if messaging is down
