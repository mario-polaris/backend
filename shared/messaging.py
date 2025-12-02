"""RabbitMQ messaging helpers shared across services."""

import asyncio
import logging
from typing import Callable, Awaitable

import aio_pika
from aio_pika import ExchangeType, Message, DeliveryMode

from shared.events import (
    EXCHANGE_NAME, DLX_EXCHANGE,
    QUEUE_PROCESSING, QUEUE_NOTIFICATION, QUEUE_BILLING,
    DLQ_PROCESSING, DLQ_NOTIFICATION, DLQ_BILLING,
    ROUTING_FILE_UPLOADED, ROUTING_FILE_PROCESSED, ROUTING_FILE_FAILED,
)

logger = logging.getLogger(__name__)


async def get_connection(rabbitmq_url: str) -> aio_pika.RobustConnection:
    return await aio_pika.connect_robust(rabbitmq_url)


async def setup_exchanges_and_queues(channel: aio_pika.Channel):
    """Declare all exchanges and queues with DLX bindings."""
    # Main exchange
    exchange = await channel.declare_exchange(
        EXCHANGE_NAME, ExchangeType.TOPIC, durable=True,
    )

    # Dead-letter exchange
    dlx = await channel.declare_exchange(
        DLX_EXCHANGE, ExchangeType.TOPIC, durable=True,
    )

    # ─── Processing queue ─────────────────────────────────
    dlq_proc = await channel.declare_queue(DLQ_PROCESSING, durable=True)
    await dlq_proc.bind(dlx, routing_key=ROUTING_FILE_UPLOADED)

    proc_queue = await channel.declare_queue(
        QUEUE_PROCESSING, durable=True,
        arguments={
            "x-dead-letter-exchange": DLX_EXCHANGE,
            "x-message-ttl": 30000,
        },
    )
    await proc_queue.bind(exchange, routing_key=ROUTING_FILE_UPLOADED)

    # ─── Notification queue ───────────────────────────────
    dlq_notif = await channel.declare_queue(DLQ_NOTIFICATION, durable=True)
    await dlq_notif.bind(dlx, routing_key=ROUTING_FILE_PROCESSED)
    await dlq_notif.bind(dlx, routing_key=ROUTING_FILE_FAILED)

    notif_queue = await channel.declare_queue(
        QUEUE_NOTIFICATION, durable=True,
        arguments={"x-dead-letter-exchange": DLX_EXCHANGE},
    )
    await notif_queue.bind(exchange, routing_key=ROUTING_FILE_PROCESSED)
    await notif_queue.bind(exchange, routing_key=ROUTING_FILE_FAILED)

    # ─── Billing queue ────────────────────────────────────
    dlq_bill = await channel.declare_queue(DLQ_BILLING, durable=True)
    await dlq_bill.bind(dlx, routing_key=ROUTING_FILE_UPLOADED)
    await dlq_bill.bind(dlx, routing_key=ROUTING_FILE_PROCESSED)

    billing_queue = await channel.declare_queue(
        QUEUE_BILLING, durable=True,
        arguments={"x-dead-letter-exchange": DLX_EXCHANGE},
    )
    await billing_queue.bind(exchange, routing_key=ROUTING_FILE_UPLOADED)
    await billing_queue.bind(exchange, routing_key=ROUTING_FILE_PROCESSED)

    return exchange


async def publish_event(
    channel: aio_pika.Channel,
    routing_key: str,
    body: bytes,
):
    """Publish an event to the main exchange."""
    exchange = await channel.get_exchange(EXCHANGE_NAME)
    await exchange.publish(
        Message(
            body=body,
            delivery_mode=DeliveryMode.PERSISTENT,
            content_type="application/json",
        ),
        routing_key=routing_key,
    )
    logger.info("Published event: %s", routing_key)


async def consume_queue(
    channel: aio_pika.Channel,
    queue_name: str,
    callback: Callable[[aio_pika.IncomingMessage], Awaitable[None]],
    prefetch_count: int = 10,
):
    """Start consuming messages from a queue."""
    await channel.set_qos(prefetch_count=prefetch_count)
    queue = await channel.get_queue(queue_name)
    await queue.consume(callback)
    logger.info("Consuming from queue: %s", queue_name)
