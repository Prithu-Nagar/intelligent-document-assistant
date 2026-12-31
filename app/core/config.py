"""Application configuration."""

from __future__ import annotations

from typing import Any, Final

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Known placeholder patterns that must never be used in production
_KNOWN_PLACEHOLDER_KEYS: Final[frozenset[str]] = frozenset(
    {
        "change-me",
        "change-me-in-production",
        "change-this-in-production",
        "dev-secret-key",
        "development-secret-key",
        "your-secret-key-here",
        "your-secret-key",
    }
)


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "Intelligent Document Assistant"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True  # Default True for local dev; prod set DEBUG=false

    DATABASE_URL: str = "postgresql+psycopg2://localhost:5432/doc_db"
    REDIS_URL: str = "redis://localhost:6379/0"

    SECRET_KEY: str = ""
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    ALGORITHM: str = "HS256"

    LLM_PROVIDER: str = "mock"
    LLM_MODEL: str = "gpt-4o-mini"
    EMBEDDING_MODEL: str = "text-embedding-3-small"
    OPENAI_API_KEY: str = ""

    UPLOAD_DIR: str = "./uploads"
    MAX_FILE_SIZE_MB: int = 20
    CHUNK_SIZE: int = 512
    CHUNK_OVERLAP: int = 50
    TOP_K: int = 5
    MAX_TOKENS: int = 2048

    @model_validator(mode="after")
    def _validate_security_settings(self) -> Settings:
        if not self.DEBUG:
            secret_lower = self.SECRET_KEY.lower()
            if secret_lower in _KNOWN_PLACEHOLDER_KEYS:
                raise ValueError(
                    "SECRET_KEY appears to be a known placeholder value"
                )
            if "change" in secret_lower and "me" in secret_lower:
                raise ValueError("SECRET_KEY appears to be a placeholder")
            if not self.SECRET_KEY:
                raise ValueError("SECRET_KEY must be set in production mode")
            if len(self.SECRET_KEY) < 32:
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters in production"
                )
        return self

    @classmethod
    def validate_for_production(cls, **kwargs: Any) -> Settings:
        if not kwargs.get("DEBUG", False):
            kwargs["DEBUG"] = False
            secret = kwargs.get("SECRET_KEY", "")
            secret_lower = secret.lower()
            if secret_lower in _KNOWN_PLACEHOLDER_KEYS:
                raise ValueError(
                    "SECRET_KEY appears to be a known placeholder value"
                )
            if "change" in secret_lower and "me" in secret_lower:
                raise ValueError("SECRET_KEY appears to be a placeholder")
            if not secret:
                raise ValueError("SECRET_KEY must be set in production mode")
            if len(secret) < 32:
                raise ValueError(
                    "SECRET_KEY must be at least 32 characters in production"
                )
        return cls(**kwargs)


def get_settings(debug: bool = False) -> Settings:
    """Factory function to get settings with proper validation.

    Use this in tests and when you need explicit control over the DEBUG
    setting.
    """
    if not debug:
        Settings.validate_for_production(DEBUG=False)
    return Settings(DEBUG=debug)


settings = Settings()
