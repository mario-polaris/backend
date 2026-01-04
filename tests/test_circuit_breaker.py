"""Tests for circuit breaker implementation."""

import pytest
from unittest.mock import AsyncMock

from gateway.app.middleware.circuit_breaker import CircuitBreaker, CircuitOpenError, CircuitState


@pytest.mark.asyncio
class TestCircuitBreaker:
    async def test_starts_closed(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        assert cb.state == CircuitState.CLOSED

    async def test_stays_closed_on_success(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        func = AsyncMock(return_value="ok")

        result = await cb.call(func)
        assert result == "ok"
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0

    async def test_opens_after_threshold(self):
        cb = CircuitBreaker("test", failure_threshold=3)
        func = AsyncMock(side_effect=Exception("fail"))

        for _ in range(3):
            with pytest.raises(Exception, match="fail"):
                await cb.call(func)

        assert cb.state == CircuitState.OPEN

    async def test_rejects_when_open(self):
        cb = CircuitBreaker("test", failure_threshold=1, recovery_timeout=9999)
        func = AsyncMock(side_effect=Exception("fail"))

        with pytest.raises(Exception):
            await cb.call(func)

        assert cb.state == CircuitState.OPEN

        with pytest.raises(CircuitOpenError):
            await cb.call(func)

    async def test_resets_on_success_after_failures(self):
        cb = CircuitBreaker("test", failure_threshold=5)
        failing_func = AsyncMock(side_effect=Exception("fail"))
        success_func = AsyncMock(return_value="ok")

        # 2 failures (below threshold)
        for _ in range(2):
            with pytest.raises(Exception):
                await cb.call(failing_func)

        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 2

        # Success resets counter
        await cb.call(success_func)
        assert cb.failure_count == 0

    async def test_half_open_after_recovery_timeout(self):
        cb = CircuitBreaker("test", failure_threshold=1, recovery_timeout=0)
        func = AsyncMock(side_effect=Exception("fail"))

        with pytest.raises(Exception):
            await cb.call(func)

        assert cb.state == CircuitState.OPEN

        # Recovery timeout is 0, so it should transition to half-open
        success_func = AsyncMock(return_value="recovered")
        result = await cb.call(success_func)
        assert result == "recovered"
        assert cb.state == CircuitState.CLOSED

    async def test_status_property(self):
        cb = CircuitBreaker("my-service", failure_threshold=3)
        status = cb.status
        assert status["name"] == "my-service"
        assert status["state"] == "closed"
        assert status["failure_count"] == 0
