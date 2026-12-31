from unittest.mock import Mock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.security import get_current_active_user
from app.db.session import get_db
from app.main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def _clean_dependency_overrides():
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def mock_auth():
    return {"Authorization": "Bearer fake-token"}


@pytest.fixture
def mock_user():
    return Mock(id=1, email="test@example.com")


@pytest.fixture
def mock_document():
    return Mock(id=1, filename="test.pdf", user_id=1, status="processed")


@pytest.fixture
def mock_conversation():
    return Mock(
        id=1,
        document_id=1,
        user_id=1,
        title="Test Conversation",
        is_active=True,
        created_at="2000-01-01T00:00:00",
        updated_at="2000-01-01T00:00:00",
    )


@pytest.fixture
def mock_messages():
    return [
        Mock(
            id=1,
            conversation_id=1,
            role="user",
            content="Hello",
            created_at="2000-01-01T00:00:00",
            citations=[],
        ),
        Mock(
            id=2,
            conversation_id=1,
            role="assistant",
            content="Hi there!",
            created_at="2000-01-01T00:00:01",
            citations=[],
        ),
    ]


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_get_conversations(
    mock_get_db, mock_get_current_user, mock_auth, mock_user, mock_conversation
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    mock_db.query.return_value.filter.return_value.all.return_value = [
        mock_conversation
    ]
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.get("/api/v1/conversations", headers=mock_auth)
    assert response.status_code == 200
    data = response.json()
    assert len(data) == 1
    assert data[0]["id"] == 1
    assert data[0]["title"] == "Test Conversation"


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_create_conversation(
    mock_get_db, mock_get_current_user, mock_auth, mock_user, mock_document
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    mock_db.query.return_value.filter.return_value.first.return_value = (
        mock_document
    )
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.post(
        "/api/v1/conversations", params={"document_id": 1}, headers=mock_auth
    )
    assert response.status_code == 200
    data = response.json()
    assert data["document_id"] == 1


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_get_conversation(
    mock_get_db,
    mock_get_current_user,
    mock_auth,
    mock_user,
    mock_conversation,
    mock_messages,
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    conv_query = Mock()
    conv_query.filter.return_value.first.return_value = mock_conversation
    msg_query = Mock()
    msg_query.filter.return_value.order_by.return_value.all.return_value = (
        mock_messages
    )
    mock_db.query.side_effect = [conv_query, msg_query]
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.get("/api/v1/conversations/1", headers=mock_auth)
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == 1
    assert len(data["messages"]) == 2


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_deactivate_conversation(
    mock_get_db, mock_get_current_user, mock_auth, mock_user, mock_conversation
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    mock_db.query.return_value.filter.return_value.first.return_value = (
        mock_conversation
    )
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.post(
        "/api/v1/conversations/1/deactivate", headers=mock_auth
    )
    assert response.status_code == 200
    assert not mock_conversation.is_active
    mock_db.commit.assert_called_once()


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_delete_conversation(
    mock_get_db, mock_get_current_user, mock_auth, mock_user, mock_conversation
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    mock_db.query.return_value.filter.return_value.first.return_value = (
        mock_conversation
    )
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.delete("/api/v1/conversations/1", headers=mock_auth)
    assert response.status_code == 200
    mock_db.delete.assert_called_once_with(mock_conversation)
    mock_db.commit.assert_called_once()


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_get_conversation_context(
    mock_get_db,
    mock_get_current_user,
    mock_auth,
    mock_user,
    mock_conversation,
    mock_messages,
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    mock_db.query.return_value.filter.return_value.first.return_value = (
        mock_conversation
    )
    query_mock = (
        mock_db.query.return_value.filter.return_value.order_by.return_value.limit
    )
    query_mock.return_value.all.return_value = mock_messages
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.get("/api/v1/conversations/1/context", headers=mock_auth)
    assert response.status_code == 200
    data = response.json()
    assert data["conversation_id"] == 1
    assert data["total_tokens"] > 0
    assert "messages" in data


@patch("app.api.v1.conversations.get_current_active_user")
@patch("app.api.v1.conversations.get_db")
def test_prune_conversation(
    mock_get_db, mock_get_current_user, mock_auth, mock_user, mock_conversation
):
    mock_get_current_user.return_value = mock_user
    mock_db = Mock()
    mock_db.query.return_value.filter.return_value.first.return_value = (
        mock_conversation
    )
    order_by_mock = mock_db.query.return_value.filter.return_value.order_by
    order_by_mock.return_value.all.return_value = []
    mock_get_db.return_value = mock_db
    app.dependency_overrides[get_current_active_user] = lambda: mock_user
    app.dependency_overrides[get_db] = lambda: mock_db

    response = client.post("/api/v1/conversations/1/prune", headers=mock_auth)
    assert response.status_code == 200
    data = response.json()
    assert "message_count" in data
    assert "pruned_count" in data
