"""Webhook management and delivery logic."""

import hashlib
import hmac
import json
import logging
import secrets
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from services.notification.app.config import settings
from services.notification.app.models.webhook import Webhook, WebhookDelivery

logger = logging.getLogger(__name__)


def generate_webhook_secret() -> str:
    return f"whsec_{secrets.token_urlsafe(32)}"


def sign_payload(payload: dict, secret: str) -> str:
    """HMAC-SHA256 signature for webhook payload verification."""
    body = json.dumps(payload, sort_keys=True, default=str)
    return hmac.new(
        secret.encode(), body.encode(), hashlib.sha256,
    ).hexdigest()


async def create_webhook(session: AsyncSession, user_id: str, url: str, events: list[str]) -> Webhook:
    webhook = Webhook(
        user_id=uuid.UUID(user_id),
        url=url,
        secret=generate_webhook_secret(),
        events=events,
    )
    session.add(webhook)
    await session.commit()
    await session.refresh(webhook)
    return webhook


async def list_webhooks(session: AsyncSession, user_id: str) -> list[Webhook]:
    result = await session.execute(
        select(Webhook)
        .where(Webhook.user_id == uuid.UUID(user_id))
        .order_by(Webhook.created_at.desc())
    )
    return list(result.scalars().all())


async def delete_webhook(session: AsyncSession, user_id: str, webhook_id: uuid.UUID) -> bool:
    result = await session.execute(
        select(Webhook)
        .where(Webhook.id == webhook_id)
        .where(Webhook.user_id == uuid.UUID(user_id))
    )
    webhook = result.scalar_one_or_none()
    if not webhook:
        return False
    await session.delete(webhook)
    await session.commit()
    return True


async def get_webhooks_for_event(session: AsyncSession, user_id: str, event_type: str) -> list[Webhook]:
    """Find all active webhooks for a user subscribed to a specific event type."""
    result = await session.execute(
        select(Webhook)
        .where(Webhook.user_id == uuid.UUID(user_id))
        .where(Webhook.is_active == True)
    )
    webhooks = result.scalars().all()
    # Filter by event type in JSON array
    return [w for w in webhooks if event_type in w.events]


async def deliver_webhook(session: AsyncSession, delivery: WebhookDelivery, webhook: Webhook):
    """Attempt to deliver a webhook payload."""
    signature = sign_payload(delivery.payload, webhook.secret)

    headers = {
        "Content-Type": "application/json",
        "X-FileForge-Signature": f"sha256={signature}",
        "X-FileForge-Event": delivery.event_type,
        "X-FileForge-Delivery": str(delivery.id),
    }

    delivery.attempt_count += 1

    try:
        async with httpx.AsyncClient(timeout=settings.webhook_timeout_seconds) as client:
            response = await client.post(
                webhook.url,
                json=delivery.payload,
                headers=headers,
            )

        delivery.last_response_status = response.status_code
        delivery.last_response_body = response.text[:1000]  # truncate

        if 200 <= response.status_code < 300:
            delivery.status = "delivered"
            delivery.delivered_at = datetime.now(timezone.utc)
            logger.info("Webhook delivered: %s -> %s (status=%d)", delivery.id, webhook.url, response.status_code)
        else:
            _schedule_retry(delivery)
            logger.warning(
                "Webhook delivery failed: %s -> %s (status=%d)",
                delivery.id, webhook.url, response.status_code,
            )

    except httpx.RequestError as e:
        delivery.last_error = str(e)
        _schedule_retry(delivery)
        logger.error("Webhook delivery error: %s -> %s (%s)", delivery.id, webhook.url, e)

    await session.commit()


def _schedule_retry(delivery: WebhookDelivery):
    if delivery.attempt_count >= settings.webhook_max_retries:
        delivery.status = "failed"
        logger.warning("Webhook delivery permanently failed after %d attempts: %s", delivery.attempt_count, delivery.id)
    else:
        delivery.status = "retrying"
        delay = settings.webhook_retry_base_delay * (2 ** (delivery.attempt_count - 1))
        delivery.next_retry_at = datetime.now(timezone.utc) + timedelta(seconds=delay)


async def list_deliveries(
    session: AsyncSession,
    user_id: str,
    webhook_id: uuid.UUID | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[WebhookDelivery], int]:
    query = (
        select(WebhookDelivery)
        .join(Webhook)
        .where(Webhook.user_id == uuid.UUID(user_id))
    )
    count_query = (
        select(func.count())
        .select_from(WebhookDelivery)
        .join(Webhook)
        .where(Webhook.user_id == uuid.UUID(user_id))
    )

    if webhook_id:
        query = query.where(WebhookDelivery.webhook_id == webhook_id)
        count_query = count_query.where(WebhookDelivery.webhook_id == webhook_id)

    query = query.order_by(WebhookDelivery.created_at.desc()).offset((page - 1) * page_size).limit(page_size)

    result = await session.execute(query)
    deliveries = list(result.scalars().all())
    count_result = await session.execute(count_query)
    total = count_result.scalar()

    return deliveries, total
