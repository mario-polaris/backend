"""Billing and usage tracking logic."""

import logging
import uuid
from datetime import datetime, timezone

from sqlalchemy import select, func, extract
from sqlalchemy.ext.asyncio import AsyncSession

from services.billing.app.config import settings
from services.billing.app.models.usage import UsageRecord, UserQuota

logger = logging.getLogger(__name__)


def current_billing_period() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m")


async def get_or_create_quota(session: AsyncSession, user_id: str) -> UserQuota:
    period = current_billing_period()
    result = await session.execute(
        select(UserQuota)
        .where(UserQuota.user_id == uuid.UUID(user_id))
        .where(UserQuota.billing_period == period)
    )
    quota = result.scalar_one_or_none()

    if not quota:
        quota = UserQuota(
            user_id=uuid.UUID(user_id),
            billing_period=period,
            uploads_count=0,
            storage_bytes_used=0,
            processing_seconds=0,
        )
        session.add(quota)
        await session.flush()

    return quota


async def record_upload(session: AsyncSession, user_id: str, file_id: str, size_bytes: int):
    """Record a file upload event and update quotas."""
    record = UsageRecord(
        user_id=uuid.UUID(user_id),
        event_type="file.uploaded",
        resource_id=file_id,
        quantity=size_bytes,
        unit="byte",
    )
    session.add(record)

    upload_count_record = UsageRecord(
        user_id=uuid.UUID(user_id),
        event_type="file.uploaded",
        resource_id=file_id,
        quantity=1,
        unit="upload",
    )
    session.add(upload_count_record)

    quota = await get_or_create_quota(session, user_id)
    quota.uploads_count += 1
    quota.storage_bytes_used += size_bytes

    await session.commit()
    logger.info("Recorded upload for user %s: %d bytes", user_id, size_bytes)


async def record_processing(session: AsyncSession, user_id: str, file_id: str, job_id: str):
    """Record a processing completion event."""
    record = UsageRecord(
        user_id=uuid.UUID(user_id),
        event_type="file.processed",
        resource_id=job_id,
        quantity=1,
        unit="processing_job",
    )
    session.add(record)

    quota = await get_or_create_quota(session, user_id)
    quota.processing_seconds += 1  # simplified, would track actual duration in prod

    await session.commit()
    logger.info("Recorded processing for user %s, job %s", user_id, job_id)


async def check_quota(session: AsyncSession, user_id: str) -> dict:
    """Check if user is within their quota limits."""
    quota = await get_or_create_quota(session, user_id)

    return {
        "allowed": quota.uploads_count < settings.free_tier_uploads_per_month
                   and quota.storage_bytes_used < settings.free_tier_storage_bytes,
        "uploads": {
            "used": quota.uploads_count,
            "limit": settings.free_tier_uploads_per_month,
            "remaining": max(0, settings.free_tier_uploads_per_month - quota.uploads_count),
            "unit": "uploads",
        },
        "storage": {
            "used": quota.storage_bytes_used,
            "limit": settings.free_tier_storage_bytes,
            "remaining": max(0, settings.free_tier_storage_bytes - quota.storage_bytes_used),
            "unit": "bytes",
        },
        "processing": {
            "used": quota.processing_seconds,
            "limit": settings.free_tier_processing_minutes * 60,
            "remaining": max(0, settings.free_tier_processing_minutes * 60 - quota.processing_seconds),
            "unit": "seconds",
        },
    }


async def get_usage_report(
    session: AsyncSession,
    user_id: str,
    period: str | None = None,
) -> dict:
    """Generate a usage report for a billing period."""
    if not period:
        period = current_billing_period()

    year, month = period.split("-")

    result = await session.execute(
        select(UsageRecord)
        .where(UsageRecord.user_id == uuid.UUID(user_id))
        .where(extract("year", UsageRecord.created_at) == int(year))
        .where(extract("month", UsageRecord.created_at) == int(month))
        .order_by(UsageRecord.created_at.desc())
    )
    records = list(result.scalars().all())

    total_uploads = sum(1 for r in records if r.unit == "upload")
    total_bytes = sum(r.quantity for r in records if r.unit == "byte")
    total_processing = sum(r.quantity for r in records if r.unit == "processing_job")

    return {
        "user_id": uuid.UUID(user_id),
        "period": period,
        "total_uploads": total_uploads,
        "total_storage_bytes": total_bytes,
        "total_processing_seconds": total_processing,
        "records": records,
    }
