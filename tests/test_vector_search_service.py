from unittest.mock import Mock

import pytest
from sqlalchemy.orm import Session

from app.services.vector_search_service import (
    SearchResult,
    VectorSearchService,
)


@pytest.fixture
def mock_db():
    return Mock(spec=Session)


@pytest.fixture
def vector_search_service():
    return VectorSearchService()


def test_vector_search_service_init(vector_search_service):
    assert vector_search_service.top_k == 5  # Default from settings


def test_search_results_dataclass():
    """Test SearchResult dataclass fields."""
    from app.models.document import DocumentChunk

    chunk = DocumentChunk(
        id=1, document_id=1, content="test content", chunk_index=0
    )
    result = SearchResult(chunk=chunk, score=0.95)
    assert result.chunk == chunk
    assert result.score == 0.95
    assert result.keyword_score == 0.0
    assert result.combined_score == 0.0


def test_cosine_similarity(vector_search_service):
    # Identical vectors
    vec = [0.5, 0.5, 0.5]
    assert vector_search_service.cosine_similarity(vec, vec) == 1.0

    # Orthogonal vectors
    vec1 = [1.0, 0.0]
    vec2 = [0.0, 1.0]
    assert vector_search_service.cosine_similarity(vec1, vec2) == 0.0

    # Empty vectors
    assert vector_search_service.cosine_similarity([], [1.0]) == 0.0
    assert vector_search_service.cosine_similarity([1.0], []) == 0.0


def test_euclidean_distance(vector_search_service):
    # Identical vectors
    vec = [1.0, 2.0, 3.0]
    assert vector_search_service.euclidean_distance(vec, vec) == 0.0

    # Different vectors
    vec1 = [0.0, 0.0]
    vec2 = [3.0, 4.0]
    assert vector_search_service.euclidean_distance(vec1, vec2) == 5.0


def test_dot_product(vector_search_service):
    vec1 = [1.0, 2.0, 3.0]
    vec2 = [4.0, 5.0, 6.0]
    # 1*4 + 2*5 + 3*6 = 4 + 10 + 18 = 32
    assert vector_search_service.dot_product(vec1, vec2) == 32.0


@pytest.mark.asyncio
async def test_search_similar_chunks(vector_search_service, mock_db):
    # Add mock chunks to the session
    from app.models.document import DocumentChunk

    chunks = [
        DocumentChunk(
            id=1,
            document_id=1,
            content="chunk 1",
            chunk_index=0,
            embedding=[0.1] * 1536,
        ),
        DocumentChunk(
            id=2,
            document_id=1,
            content="chunk 2",
            chunk_index=1,
            embedding=[0.9] * 1536,
        ),
    ]
    mock_db.query.return_value.filter.return_value.all.return_value = chunks

    results = vector_search_service.search_similar_chunks(
        mock_db, document_id=1, query_embedding=[0.9] * 1536, top_k=5
    )

    assert len(results) <= 2
    # Most similar chunk should be first
    assert results[0].chunk.id == 2


@pytest.mark.asyncio
async def test_keyword_search(vector_search_service, mock_db):
    from app.models.document import DocumentChunk

    chunks = [
        DocumentChunk(
            id=1, document_id=1, content="hello world test", chunk_index=0
        ),
        DocumentChunk(
            id=2, document_id=1, content="another chunk", chunk_index=1
        ),
    ]
    mock_db.query.return_value.filter.return_value.all.return_value = chunks

    results = vector_search_service.keyword_search(
        mock_db, document_id=1, query="hello test", top_k=5
    )

    assert len(results) >= 1  # Should find "hello world test"


@pytest.mark.asyncio
async def test_hybrid_search(vector_search_service, mock_db):
    from app.models.document import DocumentChunk

    chunks = [
        DocumentChunk(
            id=1,
            document_id=1,
            content="test content here",
            chunk_index=0,
            embedding=[0.5] * 1536,
        ),
    ]
    mock_db.query.return_value.filter.return_value.all.return_value = chunks

    results = vector_search_service.hybrid_search(
        mock_db,
        document_id=1,
        query="test",
        query_embedding=[0.5] * 1536,
        top_k=5,
    )

    # Should return results
    assert isinstance(results, list)


@pytest.mark.asyncio
async def test_rerank_results(vector_search_service):
    from app.models.document import DocumentChunk

    chunk = DocumentChunk(id=1, document_id=1, content="test", chunk_index=0)

    results = [
        SearchResult(
            chunk=chunk, score=0.8, keyword_score=0.6, combined_score=0.7
        ),
    ]

    # Test RRCF rerank
    rrf_results = vector_search_service.rerank_results(
        results, "test", method="reciprocal_rank_fusion"
    )
    assert len(rrf_results) == 1


@pytest.mark.asyncio
async def test_get_search_statistics(vector_search_service, mock_db):
    from app.models.document import DocumentChunk

    chunks = [
        DocumentChunk(
            id=1,
            document_id=1,
            content="test content",
            chunk_index=0,
            embedding=[0.5] * 1536,
        ),
        DocumentChunk(
            id=2, document_id=1, content="more content", chunk_index=1
        ),  # No embedding
    ]
    mock_db.query.return_value.filter.return_value.all.return_value = chunks

    stats = vector_search_service.get_search_statistics(mock_db, document_id=1)

    assert "total_chunks" in stats
    assert "chunks_with_embeddings" in stats
    assert "embedding_coverage" in stats
