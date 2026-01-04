"""Unit tests for auth service business logic."""

import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import uuid
from datetime import datetime, timezone

from services.auth.app.services.auth_service import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token,
    hash_token,
    create_refresh_token_value,
)


class TestPasswordHashing:
    def test_hash_and_verify(self):
        password = "secure_password_123"
        hashed = hash_password(password)
        assert hashed != password
        assert verify_password(password, hashed) is True

    def test_wrong_password_fails(self):
        hashed = hash_password("correct_password")
        assert verify_password("wrong_password", hashed) is False

    def test_different_hashes_for_same_password(self):
        password = "same_password"
        hash1 = hash_password(password)
        hash2 = hash_password(password)
        assert hash1 != hash2  # bcrypt uses random salt


class TestJWT:
    def test_create_and_decode_token(self):
        user_id = str(uuid.uuid4())
        token = create_access_token(user_id, "test@example.com", "user")
        payload = decode_access_token(token)

        assert payload is not None
        assert payload["sub"] == user_id
        assert payload["email"] == "test@example.com"
        assert payload["role"] == "user"
        assert payload["type"] == "access"

    def test_invalid_token_returns_none(self):
        assert decode_access_token("invalid.token.here") is None

    def test_empty_token_returns_none(self):
        assert decode_access_token("") is None

    @patch("services.auth.app.services.auth_service.settings")
    def test_expired_token_returns_none(self, mock_settings):
        mock_settings.jwt_secret_key = "test-secret"
        mock_settings.jwt_algorithm = "HS256"
        mock_settings.access_token_expire_minutes = -1  # already expired

        token = create_access_token(str(uuid.uuid4()), "test@example.com", "user")
        assert decode_access_token(token) is None


class TestTokenHashing:
    def test_hash_is_deterministic(self):
        token = "some_token_value"
        assert hash_token(token) == hash_token(token)

    def test_different_tokens_different_hashes(self):
        assert hash_token("token_a") != hash_token("token_b")

    def test_refresh_token_is_url_safe(self):
        token = create_refresh_token_value()
        assert len(token) > 0
        # url-safe base64 characters only
        import re
        assert re.match(r'^[A-Za-z0-9_-]+$', token)
