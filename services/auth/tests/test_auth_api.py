"""Integration tests for auth service API endpoints."""

import pytest
from unittest.mock import AsyncMock, patch, MagicMock
from datetime import datetime, timezone
import uuid

from httpx import AsyncClient, ASGITransport

from services.auth.app.main import app


@pytest.fixture
def mock_db():
    """Mock database session."""
    session = AsyncMock()
    session.__aenter__ = AsyncMock(return_value=session)
    session.__aexit__ = AsyncMock(return_value=False)
    return session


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
        assert data["service"] == "auth"


class TestRegisterEndpoint:
    @pytest.mark.asyncio
    @patch("services.auth.app.api.routes.auth_service")
    @patch("services.auth.app.api.dependencies.session_factory")
    async def test_register_success(self, mock_sf, mock_auth, client, mock_db):
        mock_sf.return_value = mock_db
        mock_user = MagicMock()
        mock_user.id = uuid.uuid4()
        mock_user.email = "new@example.com"
        mock_user.role = "user"
        mock_user.is_active = True
        mock_user.created_at = datetime.now(timezone.utc)
        mock_auth.register_user = AsyncMock(return_value=mock_user)

        response = await client.post("/auth/register", json={
            "email": "new@example.com",
            "password": "secure123456",
        })
        assert response.status_code == 201
        data = response.json()
        assert data["email"] == "new@example.com"

    @pytest.mark.asyncio
    @patch("services.auth.app.api.routes.auth_service")
    @patch("services.auth.app.api.dependencies.session_factory")
    async def test_register_duplicate_email(self, mock_sf, mock_auth, client, mock_db):
        mock_sf.return_value = mock_db
        mock_auth.register_user = AsyncMock(side_effect=ValueError("Email already registered"))

        response = await client.post("/auth/register", json={
            "email": "existing@example.com",
            "password": "secure123456",
        })
        assert response.status_code == 409

    @pytest.mark.asyncio
    async def test_register_short_password(self, client):
        response = await client.post("/auth/register", json={
            "email": "test@example.com",
            "password": "short",
        })
        assert response.status_code == 422

    @pytest.mark.asyncio
    async def test_register_invalid_email(self, client):
        response = await client.post("/auth/register", json={
            "email": "not-an-email",
            "password": "secure123456",
        })
        assert response.status_code == 422


class TestLoginEndpoint:
    @pytest.mark.asyncio
    @patch("services.auth.app.api.routes.auth_service")
    @patch("services.auth.app.api.dependencies.session_factory")
    async def test_login_success(self, mock_sf, mock_auth, client, mock_db):
        mock_sf.return_value = mock_db
        mock_user = MagicMock()
        mock_user.id = uuid.uuid4()
        mock_user.email = "test@example.com"
        mock_user.role = "user"
        mock_auth.authenticate_user = AsyncMock(return_value=mock_user)
        mock_auth.create_access_token = MagicMock(return_value="access_token")
        mock_auth.create_refresh_token = AsyncMock(return_value="refresh_token")

        response = await client.post("/auth/login", json={
            "email": "test@example.com",
            "password": "correct_password",
        })
        assert response.status_code == 200
        data = response.json()
        assert "access_token" in data
        assert "refresh_token" in data
        assert data["token_type"] == "bearer"

    @pytest.mark.asyncio
    @patch("services.auth.app.api.routes.auth_service")
    @patch("services.auth.app.api.dependencies.session_factory")
    async def test_login_invalid_credentials(self, mock_sf, mock_auth, client, mock_db):
        mock_sf.return_value = mock_db
        mock_auth.authenticate_user = AsyncMock(return_value=None)

        response = await client.post("/auth/login", json={
            "email": "test@example.com",
            "password": "wrong_password",
        })
        assert response.status_code == 401
