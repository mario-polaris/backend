import uuid
from datetime import datetime

from pydantic import BaseModel


class StepResponse(BaseModel):
    id: uuid.UUID
    name: str
    order: int
    status: str
    result: dict | None = None
    error_message: str | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None

    model_config = {"from_attributes": True}


class JobResponse(BaseModel):
    id: uuid.UUID
    file_id: uuid.UUID
    user_id: uuid.UUID
    status: str
    retry_count: int
    error_message: str | None = None
    results: dict | None = None
    started_at: datetime | None = None
    completed_at: datetime | None = None
    created_at: datetime
    steps: list[StepResponse] = []

    model_config = {"from_attributes": True}


class JobListResponse(BaseModel):
    jobs: list[JobResponse]
    total: int
    page: int
    page_size: int
