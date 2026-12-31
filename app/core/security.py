"""Security utilities."""

from __future__ import annotations

import html
import logging
import os
from datetime import UTC, datetime, timedelta
from typing import Any, cast

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from jose import JWTError, jwt
from passlib.context import CryptContext
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.redis import redis_client
from app.db.session import get_db
from app.models.user import User

logger = logging.getLogger(__name__)

pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="auth/token")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash."""
    return cast(bool, pwd_context.verify(plain_password, hashed_password))


def get_password_hash(password: str) -> str:
    """Hash a password."""
    return cast(str, pwd_context.hash(password))


def create_access_token(
    data: dict, expires_delta: timedelta | None = None
) -> str:
    """Create JWT access token."""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.now(UTC) + expires_delta
    else:
        expire = datetime.now(UTC) + timedelta(minutes=15)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.SECRET_KEY, algorithm=settings.ALGORITHM
    )
    return cast(str, encoded_jwt)


db_dependency = Depends(get_db)


async def get_current_user(
    token: str = Depends(oauth2_scheme), db: Session = db_dependency
) -> User:
    """Get current user from JWT token."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        user_id = payload.get("sub")  # type: ignore[assignment]
        if user_id is None:
            raise credentials_exception
    except JWTError:
        raise credentials_exception from None

    user = db.query(User).filter(User.id == user_id).first()  # type: ignore[operator]
    if user is None:
        raise credentials_exception
    return user


current_user_dependency = Depends(get_current_user)


async def get_current_active_user(
    current_user: User = current_user_dependency,
) -> User:
    """Get current active user."""
    if not current_user.is_active:
        raise HTTPException(status_code=400, detail="Inactive user")
    return current_user


# Additional security utility functions for testing


def verify_token(token: str) -> dict | None:
    """Verify and decode a JWT token, returning the payload if valid."""
    try:
        payload = jwt.decode(
            token, settings.SECRET_KEY, algorithms=[settings.ALGORITHM]
        )
        return cast(dict[Any, Any] | None, payload)
    except JWTError:
        return None


def validate_file_type(filename: str) -> bool:
    """Validate file type by extension. Returns True if allowed,
    False otherwise."""
    allowed_extensions = {".pdf", ".docx", ".doc", ".txt", ".md", ".rtf"}
    if not filename:
        return False
    ext = os.path.splitext(filename.lower())[1]
    return ext in allowed_extensions


def validate_file_size(size_bytes: int) -> bool:
    """Validate file size against maximum allowed size."""
    if size_bytes is None:
        return True  # Allow None sizes (will be validated elsewhere)
    max_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024
    return size_bytes <= max_size


def sanitize_input(text: str) -> str:
    """Sanitize user input by escaping HTML entities."""
    if not text:
        return text
    # Use quote=False to preserve single quotes (common in SQL/text)
    return html.escape(text, quote=False)


def rate_limit_key(identifier: str, action: str) -> str:
    """Generate a rate limit key for an identifier and action."""
    return f"rate_limit:{identifier}:{action}"


async def check_rate_limit(
    key: str, max_requests: int, window_seconds: int
) -> bool:
    """Check if request is within rate limit.

    Returns True if allowed, False if exceeded.
    """
    if not redis_client:
        return True  # Allow if Redis unavailable (graceful degradation)

    try:
        current: int = await redis_client.incr(key)
        if current == 1:
            await redis_client.expire(key, window_seconds)
        return current <= max_requests
    except Exception:  # noqa: BLE001
        return True  # Allow on error
