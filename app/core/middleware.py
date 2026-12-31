"""Rate limiting middleware."""

from __future__ import annotations

import logging
from collections.abc import Callable

from fastapi import HTTPException, Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.redis import redis_client

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    def __init__(
        self,
        app: ASGIApp,
        requests_per_minute: int = 60,
        window_seconds: int = 60,
    ):
        super().__init__(app)
        self.requests_per_minute = requests_per_minute
        self.window_seconds = window_seconds

    async def dispatch(
        self, request: Request, call_next: Callable
    ) -> Response:
        # Skip rate limiting for health checks
        if request.url.path == "/health":
            return await call_next(request)  # type: ignore[no-any-return]

        # Get client identifier (IP address or user ID)
        client_ip = request.client.host if request.client else "unknown"
        user_id = getattr(request.state, "user_id", None)
        identifier = f"user:{user_id}" if user_id else f"ip:{client_ip}"

        # Check rate limit with Redis
        if redis_client:
            key = f"rate_limit:{identifier}:{request.url.path}"
            try:
                current = await redis_client.incr(key)

                if current == 1:
                    await redis_client.expire(key, self.window_seconds)

                if current > self.requests_per_minute:
                    raise HTTPException(
                        status_code=429,
                        detail="Rate limit exceeded. Try again later.",
                    )
            except Exception as e:  # noqa: BLE001
                # Log but don't block - graceful degradation
                logger.warning(f"Rate limiting check failed: {e}")
        else:
            # Log when Redis is unavailable for rate limiting
            logger.warning(
                f"Rate limiting disabled: Redis client unavailable "
                f"(client: {client_ip}, path: {request.url.path})"
            )

        response = await call_next(request)
        return response  # type: ignore[no-any-return]
