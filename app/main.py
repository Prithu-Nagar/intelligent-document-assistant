"""FastAPI application entrypoint."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1 import auth, conversations, documents
from app.core.config import _KNOWN_PLACEHOLDER_KEYS, settings
from app.core.middleware import RateLimitMiddleware
from app.core.redis import close_redis, init_redis


def _validate_production_settings() -> None:
    if not settings.DEBUG:
        secret = settings.SECRET_KEY
        secret_lower = secret.lower()
        if secret_lower in _KNOWN_PLACEHOLDER_KEYS:
            raise RuntimeError(
                "SECRET_KEY appears to be a known placeholder value"
            )
        if "change" in secret_lower and "me" in secret_lower:
            raise RuntimeError("SECRET_KEY appears to be a placeholder")
        if not secret:
            raise RuntimeError("SECRET_KEY must be set in production mode")
        if len(secret) < 32:
            raise RuntimeError(
                "SECRET_KEY must be at least 32 characters in production"
            )


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    _validate_production_settings()
    await init_redis()
    yield
    await close_redis()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description=(
        "Intelligent document Q&A using Retrieval-Augmented Generation"
    ),
    lifespan=lifespan,
)

# Configure CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # In production, specify exact origins
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add rate limiting middleware
app.add_middleware(RateLimitMiddleware, requests_per_minute=60)


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "healthy", "version": settings.APP_VERSION}


app.include_router(auth.router, prefix="/api/v1/auth", tags=["auth"])
app.include_router(
    documents.router, prefix="/api/v1/documents", tags=["documents"]
)
app.include_router(
    conversations.router,
    prefix="/api/v1/conversations",
    tags=["conversations"],
)
