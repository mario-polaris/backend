"""Billing service REST API — quota checks and usage reports."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from services.billing.app.api.dependencies import get_session, get_user_id
from services.billing.app.services import billing_service

router = APIRouter(tags=["billing"])


@router.get("/usage/quota")
async def get_quota_status(
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    """Check current quota status for the authenticated user."""
    quota = await billing_service.check_quota(session, user_id)
    return {
        "user_id": user_id,
        "billing_period": billing_service.current_billing_period(),
        **quota,
    }


@router.get("/usage/report")
async def get_usage_report(
    period: str | None = Query(None, description="Billing period in YYYY-MM format"),
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    """Get detailed usage report for a billing period."""
    return await billing_service.get_usage_report(session, user_id, period)


@router.get("/usage/check")
async def check_can_upload(
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    """Quick check if user is allowed to upload (within quota)."""
    quota = await billing_service.check_quota(session, user_id)
    return {"allowed": quota["allowed"]}
