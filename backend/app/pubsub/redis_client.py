"""Singleton aioredis client.

`redis.asyncio` (the v5+ module path) replaces the deprecated `aioredis`
package and is the same library that powers `redis-py`.
"""
from __future__ import annotations

import redis.asyncio as redis_async

from app.core.config import settings

_client: redis_async.Redis | None = None


async def get_redis() -> redis_async.Redis:
    """Return the process-wide Redis client, opening a pool on first use."""
    global _client
    if _client is None:
        _client = redis_async.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
            health_check_interval=30,
        )
    return _client


async def close_redis() -> None:
    """Close the pool. Called from the FastAPI lifespan on shutdown."""
    global _client
    if _client is not None:
        await _client.aclose()
        _client = None
