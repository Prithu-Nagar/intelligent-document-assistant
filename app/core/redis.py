"""Redis client utilities."""

from __future__ import annotations

import redis.asyncio as redis

from app.core.config import settings

redis_client: redis.Redis | None = None


async def init_redis() -> None:
    """Initialize Redis client."""
    global redis_client
    redis_client = redis.from_url(
        settings.REDIS_URL, encoding="utf-8", decode_responses=False
    )
    try:
        await redis_client.ping()
    except Exception:  # noqa: BLE001
        redis_client = None


async def close_redis() -> None:
    """Close Redis client."""
    global redis_client
    if redis_client:
        await redis_client.close()
        redis_client = None


async def get_redis() -> redis.Redis | None:
    """Get Redis client."""
    return redis_client
