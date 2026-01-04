"""Integration tests for upload service API."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone
import uuid

from httpx import AsyncClient, ASGITransport

from services.upload.app.main import app


@pytest.fixture
def client():
    transport = ASGITransport(app=app)
    return AsyncClient(transport=transport, base_url="http://test")


class TestHealthEndpoint:
    @pytest.mark.asyncio
    async def test_health_returns_ok(self, client):
        response = await client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert data["service"] == "upload"


class TestFileListEndpoint:
    @pytest.mark.asyncio
    async def test_list_files_requires_auth(self, client):
        response = await client.get("/files/")
        assert response.status_code == 401

    @pytest.mark.asyncio
    @patch("services.upload.app.api.routes.upload_service")
    @patch("services.upload.app.api.dependencies.session_factory")
    async def test_list_files_returns_paginated(self, mock_sf, mock_upload, client):
        mock_session = AsyncMock()
        mock_session.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session.__aexit__ = AsyncMock(return_value=False)
        mock_sf.return_value = mock_session

        mock_file = MagicMock()
        mock_file.id = uuid.uuid4()
        mock_file.user_id = uuid.uuid4()
        mock_file.filename = "test.jpg"
        mock_file.content_type = "image/jpeg"
        mock_file.size_bytes = 1024
        mock_file.status = "uploaded"
        mock_file.created_at = datetime.now(timezone.utc)

        mock_upload.list_files = AsyncMock(return_value=([mock_file], 1))

        response = await client.get(
            "/files/",
            headers={"x-user-id": str(uuid.uuid4())},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
        assert len(data["files"]) == 1
        assert data["page"] == 1


class TestFileUploadEndpoint:
    @pytest.mark.asyncio
    async def test_upload_requires_auth(self, client):
        response = await client.post("/files/")
        assert response.status_code == 401
