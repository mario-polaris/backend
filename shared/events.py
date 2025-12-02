"""
Event contracts shared across services.
All inter-service events are defined here to ensure consistency.
"""

from dataclasses import dataclass, asdict
from datetime import datetime, timezone
import json
import uuid


# ─── Exchange / Queue names ──────────────────────────────────────────

EXCHANGE_NAME = "fileforge.events"

QUEUE_PROCESSING = "fileforge.processing"
QUEUE_NOTIFICATION = "fileforge.notification"
QUEUE_BILLING = "fileforge.billing"

# Dead-letter
DLX_EXCHANGE = "fileforge.dlx"
DLQ_PROCESSING = "fileforge.dlq.processing"
DLQ_NOTIFICATION = "fileforge.dlq.notification"
DLQ_BILLING = "fileforge.dlq.billing"

# ─── Routing keys ────────────────────────────────────────────────────

ROUTING_FILE_UPLOADED = "file.uploaded"
ROUTING_FILE_PROCESSED = "file.processed"
ROUTING_FILE_FAILED = "file.failed"


# ─── Event schemas ───────────────────────────────────────────────────

@dataclass
class BaseEvent:
    event_id: str
    event_type: str
    timestamp: str
    trace_id: str | None = None

    def to_json(self) -> bytes:
        return json.dumps(asdict(self)).encode()

    @classmethod
    def from_json(cls, data: bytes):
        return cls(**json.loads(data))


@dataclass
class FileUploadedEvent(BaseEvent):
    user_id: str = ""
    file_id: str = ""
    filename: str = ""
    content_type: str = ""
    size_bytes: int = 0
    storage_key: str = ""

    @classmethod
    def create(cls, user_id: str, file_id: str, filename: str,
               content_type: str, size_bytes: int, storage_key: str,
               trace_id: str | None = None):
        return cls(
            event_id=str(uuid.uuid4()),
            event_type=ROUTING_FILE_UPLOADED,
            timestamp=datetime.now(timezone.utc).isoformat(),
            trace_id=trace_id,
            user_id=user_id,
            file_id=file_id,
            filename=filename,
            content_type=content_type,
            size_bytes=size_bytes,
            storage_key=storage_key,
        )


@dataclass
class FileProcessedEvent(BaseEvent):
    user_id: str = ""
    file_id: str = ""
    job_id: str = ""
    results: dict | None = None

    @classmethod
    def create(cls, user_id: str, file_id: str, job_id: str,
               results: dict, trace_id: str | None = None):
        return cls(
            event_id=str(uuid.uuid4()),
            event_type=ROUTING_FILE_PROCESSED,
            timestamp=datetime.now(timezone.utc).isoformat(),
            trace_id=trace_id,
            user_id=user_id,
            file_id=file_id,
            job_id=job_id,
            results=results,
        )


@dataclass
class FileFailedEvent(BaseEvent):
    user_id: str = ""
    file_id: str = ""
    job_id: str = ""
    error: str = ""

    @classmethod
    def create(cls, user_id: str, file_id: str, job_id: str,
               error: str, trace_id: str | None = None):
        return cls(
            event_id=str(uuid.uuid4()),
            event_type=ROUTING_FILE_FAILED,
            timestamp=datetime.now(timezone.utc).isoformat(),
            trace_id=trace_id,
            user_id=user_id,
            file_id=file_id,
            job_id=job_id,
            error=error,
        )
