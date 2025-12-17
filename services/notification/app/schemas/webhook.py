import uuid
from datetime import datetime

from pydantic import BaseModel, HttpUrl, Field


class CreateWebhookRequest(BaseModel):
    url: HttpUrl
    events: list[str] = Field(
        default=["file.processed", "file.failed"],
        description="Event types to subscribe to",
    )


class WebhookResponse(BaseModel):
    id: uuid.UUID
    url: str
    secret: str
    events: list[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class WebhookListItem(BaseModel):
    id: uuid.UUID
    url: str
    events: list[str]
    is_active: bool
    created_at: datetime

    model_config = {"from_attributes": True}


class DeliveryResponse(BaseModel):
    id: uuid.UUID
    webhook_id: uuid.UUID
    event_type: str
    status: str
    attempt_count: int
    last_response_status: int | None = None
    last_error: str | None = None
    delivered_at: datetime | None = None
    created_at: datetime

    model_config = {"from_attributes": True}


class DeliveryListResponse(BaseModel):
    deliveries: list[DeliveryResponse]
    total: int
    page: int
    page_size: int
