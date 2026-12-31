"""Authentication service."""

from __future__ import annotations

from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.security import (
    create_access_token,
    get_password_hash,
    verify_password,
)
from app.db.session import SessionLocal
from app.models.user import User


class AuthService:
    def __init__(self):
        pass

    def authenticate_user(
        self, email: str, password: str, db: Session
    ) -> User | None:
        """Authenticate user by email and password."""
        user = db.query(User).filter(User.email == email).first()
        if not user:
            return None
        if not verify_password(password, user.hashed_password):  # type: ignore[arg-type]
            return None
        return user

    def register_user(
        self,
        email: str,
        password: str,
        full_name: str | None = None,
        db: Session | None = None,
    ) -> User:
        """Register a new user."""
        close_db = False
        if db is None:
            db = SessionLocal()
            close_db = True

        try:
            # Check if user already exists
            existing_user = db.query(User).filter(User.email == email).first()
            if existing_user:
                raise ValueError("User with this email already exists")

            # Create new user
            hashed_password = get_password_hash(password)
            user = User(
                email=email,
                hashed_password=hashed_password,
                full_name=full_name,
                is_active=True,
                is_superuser=False,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            return user
        finally:
            if close_db:
                db.close()

    def create_access_token(
        self, user_id: int, expires_delta: timedelta | None = None
    ) -> str:
        """Create access token for user."""
        return create_access_token(
            data={"sub": str(user_id)}, expires_delta=expires_delta
        )

    def get_user_by_email(self, email: str, db: Session) -> User | None:
        """Get user by email."""
        return db.query(User).filter(User.email == email).first()

    def get_user_by_id(self, user_id: int, db: Session) -> User | None:
        """Get user by ID."""
        return db.query(User).filter(User.id == user_id).first()
