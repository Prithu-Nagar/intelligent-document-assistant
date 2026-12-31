import asyncio
from unittest.mock import AsyncMock, patch

from app.core.config import Settings
from app.core.security import (
    check_rate_limit,
    create_access_token,
    get_password_hash,
    rate_limit_key,
    sanitize_input,
    validate_file_size,
    validate_file_type,
    verify_password,
    verify_token,
)


def test_database_default_has_no_embedded_credentials() -> None:
    """Default DATABASE_URL must not contain embedded passwords."""
    default_url = Settings.model_fields["DATABASE_URL"].default
    assert "postgres:" not in default_url
    assert "doc:" not in default_url
    assert "password" not in default_url


def test_secret_key_is_not_a_placeholder() -> None:
    """Default SECRET_KEY must not be an obvious placeholder."""
    default_key = Settings.model_fields["SECRET_KEY"].default
    assert default_key == ""  # Empty default forces env var in production


def test_secret_key_default_empty_forces_env() -> None:
    """Empty SECRET_KEY default forces environment variable
    configuration in production."""
    with patch.dict("os.environ", {}, clear=True):
        try:
            Settings(DEBUG=False, SECRET_KEY="")
            raise AssertionError("Should have raised ValueError")
        except ValueError as e:
            assert "must be set" in str(e)


def test_secret_key_placeholder_raises_error() -> None:
    """Placeholder SECRET_KEY values raise ValueError in production."""
    with patch.dict("os.environ", {}, clear=True):
        try:
            Settings(DEBUG=False, SECRET_KEY="change-me-in-production")
            raise AssertionError("Should have raised ValueError")
        except ValueError as e:
            assert "placeholder" in str(e).lower()


def test_secret_key_too_short_raises_error() -> None:
    """Short SECRET_KEY raises ValueError in production."""
    with patch.dict("os.environ", {}, clear=True):
        try:
            Settings(DEBUG=False, SECRET_KEY="short")
            raise AssertionError("Should have raised ValueError")
        except ValueError as e:
            assert "at least 32 characters" in str(e)


def test_env_example_has_no_credentials() -> None:
    """.env.example must not contain embedded credentials."""
    with open(".env.example") as f:
        content = f.read()
    assert "doc:docpassword" not in content
    assert "postgres:postgres" not in content
    assert "your-openai-key" not in content


def test_password_hashing() -> None:
    password = "test_password_123"
    hashed = get_password_hash(password)

    # Hash should be different from plain password
    assert hashed != password
    assert len(hashed) > 20

    # Verification should work
    assert verify_password(password, hashed)
    assert not verify_password("wrong_password", hashed)


@patch("app.core.security.jwt.encode")
def test_create_access_token(mock_jwt_encode) -> None:
    mock_jwt_encode.return_value = "fake_token"

    data = {"sub": "test@example.com", "user_id": 1}
    token = create_access_token(data)

    assert token == "fake_token"
    mock_jwt_encode.assert_called_once()


@patch("app.core.security.jwt.decode")
def test_verify_token_valid(mock_jwt_decode) -> None:
    mock_jwt_decode.return_value = {"sub": "test@example.com", "user_id": 1}

    payload = verify_token("fake_token")
    assert payload is not None
    assert payload["sub"] == "test@example.com"
    assert payload["user_id"] == 1


@patch("app.core.security.jwt.decode")
def test_verify_token_invalid(mock_jwt_decode) -> None:
    from jose import JWTError

    mock_jwt_decode.side_effect = JWTError("Invalid token")

    payload = verify_token("fake_token")
    assert payload is None


def test_validate_file_type() -> None:
    # Valid file types
    assert validate_file_type("document.pdf")
    assert validate_file_type("document.docx")
    assert validate_file_type("document.txt")
    assert validate_file_type("document.md")

    # Invalid file types
    assert not validate_file_type("document.exe")
    assert not validate_file_type("document.js")
    assert not validate_file_type("document")


def test_validate_file_size() -> None:
    # Valid sizes
    assert validate_file_size(1024)  # 1KB
    assert validate_file_size(10 * 1024 * 1024)  # 10MB
    assert validate_file_size(0)  # 0 bytes

    # Invalid sizes (assuming 100MB limit)
    assert not validate_file_size(101 * 1024 * 1024)  # 101MB
    assert not validate_file_size(150 * 1024 * 1024)  # 150MB


def test_sanitize_input() -> None:
    # Normal text
    assert sanitize_input("Hello world") == "Hello world"

    # HTML tags should be escaped (html.escape with quote=False)
    result = sanitize_input("<script>alert('xss')</script>")
    assert "<script>" not in result
    assert "&lt;script&gt;" in result

    result = sanitize_input("<img src=x onerror=alert(1)>")
    assert "<img" not in result
    assert "&lt;img" in result

    # SQL injection attempts - html.escape doesn't affect SQL chars
    assert "DROP TABLE" in sanitize_input("DROP TABLE users; --")
    assert "'" in sanitize_input("' OR 1=1 --")


def test_rate_limit_key() -> None:
    key = rate_limit_key("127.0.0.1", "login")
    assert key == "rate_limit:127.0.0.1:login"

    key = rate_limit_key("192.168.1.1", "upload")
    assert key == "rate_limit:192.168.1.1:upload"


@patch("app.core.security.redis_client")
def test_check_rate_limit(mock_redis) -> None:
    mock_redis.incr = AsyncMock(return_value=1)
    mock_redis.expire = AsyncMock(return_value=True)
    # First request - should pass (counter becomes 1, expire is set)
    assert asyncio.run(check_rate_limit("test_key", 5, 60))

    # Simulate hitting limit (counter becomes 6, exceeds max of 5)
    mock_redis.incr = AsyncMock(return_value=6)
    assert not asyncio.run(check_rate_limit("test_key", 5, 60))

    # Under limit (counter becomes 3)
    mock_redis.incr = AsyncMock(return_value=3)
    assert asyncio.run(check_rate_limit("test_key", 5, 60))


def test_audit_logging() -> None:
    from app.core.audit import audit_log

    with patch("app.core.audit.logger") as mock_logger:
        audit_log(
            "user_login", user_id=1, ip_address="127.0.0.1", success=True
        )
        mock_logger.info.assert_called_once()

        audit_log(
            "document_upload",
            user_id=1,
            resource_type="document",
            resource_id="1",
            ip_address="127.0.0.1",
            success=True,
            details={"filename": "test.pdf", "file_size": 1024},
        )
        # After second call, info should have been called twice total
        assert mock_logger.info.call_count == 2
