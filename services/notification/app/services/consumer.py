"""RabbitMQ consumer for notification events (file.processed, file.failed)."""

import asyncio
import json
import logging

import aio_pika

from services.notification.app.config import settings
from services.notification.app.models.webhook import WebhookDelivery
from services.notification.app.services.webhook_service import (
    get_webhooks_for_event, deliver_webhook,
)
from shared.database import create_db_engine, create_session_factory
from shared.events import QUEUE_NOTIFICATION
from shared.messaging import get_connection, setup_exchanges_and_queues

logger = logging.getLogger(__name__)


async def start_consumer():
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    connection = await get_connection(settings.rabbitmq_url)
    channel = await connection.channel()
    await channel.set_qos(prefetch_count=10)
    await setup_exchanges_and_queues(channel)

    queue = await channel.get_queue(QUEUE_NOTIFICATION)

    async def on_message(message: aio_pika.IncomingMessage):
        async with message.process():
            try:
                data = json.loads(message.body)
                event_type = data.get("event_type", "")
                user_id = data.get("user_id", "")

                if not user_id or not event_type:
                    logger.warning("Received malformed event: %s", data)
                    return

                logger.info("Processing notification for event %s, user %s", event_type, user_id)

                async with session_factory() as session:
                    webhooks = await get_webhooks_for_event(session, user_id, event_type)

                    for webhook in webhooks:
                        delivery = WebhookDelivery(
                            webhook_id=webhook.id,
                            event_type=event_type,
                            payload=data,
                            status="pending",
                        )
                        session.add(delivery)
                        await session.flush()

                        await deliver_webhook(session, delivery, webhook)

            except Exception as e:
                logger.error("Error processing notification: %s", e)

    await queue.consume(on_message)
    logger.info("Notification consumer started, waiting for messages...")

    try:
        await asyncio.Future()
    finally:
        await connection.close()


async def retry_failed_deliveries():
    """Background task that retries failed webhook deliveries."""
    engine = create_db_engine(settings.database_url)
    session_factory = create_session_factory(engine)

    while True:
        try:
            async with session_factory() as session:
                from sqlalchemy import select
                from datetime import datetime, timezone
                from services.notification.app.models.webhook import Webhook

                result = await session.execute(
                    select(WebhookDelivery)
                    .where(WebhookDelivery.status == "retrying")
                    .where(WebhookDelivery.next_retry_at <= datetime.now(timezone.utc))
                    .limit(50)
                )
                deliveries = result.scalars().all()

                for delivery in deliveries:
                    webhook_result = await session.execute(
                        select(Webhook).where(Webhook.id == delivery.webhook_id)
                    )
                    webhook = webhook_result.scalar_one_or_none()
                    if webhook and webhook.is_active:
                        await deliver_webhook(session, delivery, webhook)
                    else:
                        delivery.status = "failed"
                        delivery.last_error = "Webhook deactivated or deleted"
                        await session.commit()

        except Exception as e:
            logger.error("Error in retry loop: %s", e)

        await asyncio.sleep(10)
