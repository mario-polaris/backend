"""Tests for shared event contracts."""

import json
import uuid

from shared.events import FileUploadedEvent, FileProcessedEvent, FileFailedEvent


class TestFileUploadedEvent:
    def test_create_and_serialize(self):
        event = FileUploadedEvent.create(
            user_id="user-123",
            file_id="file-456",
            filename="photo.jpg",
            content_type="image/jpeg",
            size_bytes=1024,
            storage_key="user-123/abc/photo.jpg",
        )
        assert event.event_type == "file.uploaded"
        assert event.user_id == "user-123"
        assert event.file_id == "file-456"

        # Serialize and deserialize
        data = event.to_json()
        parsed = json.loads(data)
        assert parsed["event_type"] == "file.uploaded"
        assert parsed["filename"] == "photo.jpg"

    def test_event_id_is_unique(self):
        e1 = FileUploadedEvent.create("u", "f", "n", "c", 0, "k")
        e2 = FileUploadedEvent.create("u", "f", "n", "c", 0, "k")
        assert e1.event_id != e2.event_id


class TestFileProcessedEvent:
    def test_create_with_results(self):
        event = FileProcessedEvent.create(
            user_id="user-123",
            file_id="file-456",
            job_id="job-789",
            results={"thumbnail_key": "thumb.jpg", "width": 1920},
        )
        assert event.event_type == "file.processed"
        assert event.results["width"] == 1920

        data = json.loads(event.to_json())
        assert data["job_id"] == "job-789"


class TestFileFailedEvent:
    def test_create_with_error(self):
        event = FileFailedEvent.create(
            user_id="user-123",
            file_id="file-456",
            job_id="job-789",
            error="Processing timeout",
        )
        assert event.event_type == "file.failed"
        assert event.error == "Processing timeout"
