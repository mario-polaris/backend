import pytest


@pytest.fixture(autouse=True)
def _env_setup(monkeypatch):
    """Set test environment variables."""
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost:5432/test_auth")
    monkeypatch.setenv("REDIS_URL", "redis://localhost:6379/1")
    monkeypatch.setenv("JWT_SECRET_KEY", "test-secret-key-not-for-production")
    monkeypatch.setenv("JAEGER_ENDPOINT", "")
