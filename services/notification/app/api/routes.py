"""Notification service REST API — webhook management and delivery logs."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from services.notification.app.api.dependencies import get_session, get_user_id
from services.notification.app.schemas.webhook import (
    CreateWebhookRequest, WebhookResponse, WebhookListItem,
    DeliveryResponse, DeliveryListResponse,
)
from services.notification.app.services import webhook_service

router = APIRouter(tags=["webhooks"])


@router.post("/webhooks", response_model=WebhookResponse, status_code=status.HTTP_201_CREATED)
async def create_webhook(
    body: CreateWebhookRequest,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    webhook = await webhook_service.create_webhook(
        session, user_id, str(body.url), body.events,
    )
    return webhook


@router.get("/webhooks", response_model=list[WebhookListItem])
async def list_webhooks(
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    return await webhook_service.list_webhooks(session, user_id)


@router.delete("/webhooks/{webhook_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_webhook(
    webhook_id: uuid.UUID,
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    deleted = await webhook_service.delete_webhook(session, user_id, webhook_id)
    if not deleted:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Webhook not found")


@router.get("/webhooks/{webhook_id}/deliveries", response_model=DeliveryListResponse)
async def list_deliveries(
    webhook_id: uuid.UUID,
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    user_id: str = Depends(get_user_id),
    session: AsyncSession = Depends(get_session),
):
    deliveries, total = await webhook_service.list_deliveries(
        session, user_id, webhook_id, page, page_size,
    )
    return DeliveryListResponse(deliveries=deliveries, total=total, page=page, page_size=page_size)
