import pytest

from app.services.llm_service import LLMProvider, LLMService


@pytest.fixture
def llm_service():
    return LLMService()


def test_llm_service_init(llm_service):
    assert llm_service.max_tokens == 2048
    assert llm_service.temperature == 0.7


def test_estimate_tokens(llm_service):
    # Simple estimation
    tokens = llm_service.estimate_tokens("Hello world")
    assert tokens > 0
    assert tokens < 10

    # Empty string
    assert llm_service.estimate_tokens("") == 0


def test_truncate_context(llm_service):
    # Text shorter than limit
    text = "Short text"
    truncated = llm_service.truncate_context(text, 100)
    assert truncated == text

    # Text longer than limit - should be truncated
    long_text = "word " * 200  # ~800 chars
    truncated = llm_service.truncate_context(long_text, 50)
    assert len(truncated) < len(long_text)
    # Token estimation is approximate, allow some margin
    assert llm_service.estimate_tokens(truncated) <= 60


def test_generate_mock_response(llm_service):
    """Test mock response generation."""
    response = llm_service._generate_mock_response(
        "Some context", "What is this?"
    )
    assert isinstance(response, str)
    assert len(response) > 0


@pytest.mark.asyncio
async def test_generate_response_mock(llm_service):
    """Test generate_response with mock provider."""
    llm_service.provider = LLMProvider.MOCK
    response = await llm_service.generate_response(
        prompt="Test prompt", context="Test context", question="Test question"
    )
    assert isinstance(response, str)


@pytest.mark.asyncio
async def test_generate_stream_mock(llm_service):
    """Test generate_stream with mock provider."""
    llm_service.provider = LLMProvider.MOCK
    chunks = []
    async for chunk in llm_service.generate_stream(
        prompt="Test prompt", context="Test context", question="Test question"
    ):
        chunks.append(chunk)

    assert len(chunks) > 0
    # Check that chunks are strings
    for chunk in chunks:
        assert isinstance(chunk, str)
