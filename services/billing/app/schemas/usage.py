import uuid
from datetime import datetime

from pydantic import BaseModel


class QuotaStatusResponse(BaseModel):
    user_id: uuid.UUID
    billing_period: str
    uploads: UsageCounter
    storage: UsageCounter
    processing: UsageCounter


class UsageCounter(BaseModel):
    used: int
    limit: int
    remaining: int
    unit: str


# Need to rebuild model since UsageCounter is used before definition
class QuotaStatusResponse(BaseModel):
    user_id: uuid.UUID
    billing_period: str
    uploads: "UsageCounter"
    storage: "UsageCounter"
    processing: "UsageCounter"


class UsageRecordResponse(BaseModel):
    id: uuid.UUID
    event_type: str
    resource_id: str
    quantity: int
    unit: str
    created_at: datetime

    model_config = {"from_attributes": True}


class UsageReportResponse(BaseModel):
    user_id: uuid.UUID
    period: str
    total_uploads: int
    total_storage_bytes: int
    total_processing_seconds: int
    records: list[UsageRecordResponse]
