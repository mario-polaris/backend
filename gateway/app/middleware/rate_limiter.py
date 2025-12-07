"""Sliding window rate limiter backed by Redis."""

import logging
import time

import redis.asyncio as redis
from fastapi import Request, HTTPException, status

from gateway.app.config import settings

logger = logging.getLogger(__name__)

_redis: redis.Redis | None = None


async def get_redis() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.from_url(settings.redis_url, decode_responses=True)
    return _redis


async def close_redis():
    global _redis
    if _redis:
        await _redis.close()
        _redis = None


async def check_rate_limit(request: Request, user_id: str | None = None):
    """
    Sliding window rate limiter.
    Uses client IP for unauthenticated requests, user_id for authenticated ones.
    """
    identifier = user_id or request.client.host
    key = f"ratelimit:{identifier}"
    now = time.time()
    window_start = now - settings.rate_limit_window_seconds

    try:
        r = await get_redis()
        pipe = r.pipeline()

        # Remove expired entries
        pipe.zremrangebyscore(key, 0, window_start)
        # Count remaining entries in window
        pipe.zcard(key)
        # Add current request
        pipe.zadd(key, {f"{now}": now})
        # Set TTL on the key
        pipe.expire(key, settings.rate_limit_window_seconds)

        results = await pipe.execute()
        request_count = results[1]

        if request_count >= settings.rate_limit_requests:
            logger.warning("Rate limit exceeded for %s", identifier)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded",
                headers={
                    "X-RateLimit-Limit": str(settings.rate_limit_requests),
                    "X-RateLimit-Remaining": "0",
                    "Retry-After": str(settings.rate_limit_window_seconds),
                },
            )

        # Add rate limit headers to response (picked up by middleware)
        request.state.rate_limit_remaining = settings.rate_limit_requests - request_count - 1
        request.state.rate_limit_limit = settings.rate_limit_requests

    except redis.RedisError as e:
        # If Redis is down, allow the request (fail-open)
        logger.error("Redis error in rate limiter: %s", e)
