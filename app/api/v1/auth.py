"""Auth API endpoints."""

from __future__ import annotations

from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_active_user
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import Token, UserCreate, UserLogin, UserResponse
from app.services.auth_service import AuthService

router = APIRouter()
auth_service = AuthService()
db_dependency = Depends(get_db)
current_user_dependency = Depends(get_current_active_user)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
)
async def register(user_data: UserCreate, db: Session = db_dependency):
    """Register a new user."""
    try:
        user = auth_service.register_user(
            email=user_data.email,
            password=user_data.password,
            full_name=user_data.full_name,
            db=db,
        )
        return UserResponse(
            id=user.id,  # type: ignore[arg-type]
            email=user.email,  # type: ignore[arg-type]
            full_name=user.full_name,  # type: ignore[arg-type]
            is_active=user.is_active,  # type: ignore[arg-type]
            is_superuser=user.is_superuser,  # type: ignore[arg-type]
            created_at=user.created_at,  # type: ignore[arg-type]
        )
    except ValueError as e:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST, detail=str(e)
        ) from e


@router.post("/login", response_model=Token)
async def login(user_data: UserLogin, db: Session = db_dependency):
    """Login user and return access token."""
    user = auth_service.authenticate_user(
        email=user_data.email, password=user_data.password, db=db
    )
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    access_token_expires = timedelta(
        minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
    )
    access_token = auth_service.create_access_token(
        user_id=int(user.id),
        expires_delta=access_token_expires,  # type: ignore[arg-type]
    )

    return Token(access_token=access_token, token_type="bearer")


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(current_user: User = current_user_dependency):
    """Get current user info."""
    return UserResponse(
        id=current_user.id,  # type: ignore[arg-type]
        email=current_user.email,  # type: ignore[arg-type]
        full_name=current_user.full_name,  # type: ignore[arg-type]
        is_active=current_user.is_active,  # type: ignore[arg-type]
        is_superuser=current_user.is_superuser,  # type: ignore[arg-type]
        created_at=current_user.created_at,  # type: ignore[arg-type]
    )
