"""Vector search service for similarity search and hybrid search."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, cast

import numpy as np
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.document import DocumentChunk


@dataclass
class SearchResult:
    """Result of a vector search."""

    chunk: DocumentChunk
    score: float
    keyword_score: float = 0.0
    combined_score: float = 0.0


class VectorSearchService:
    """Service for vector similarity search and hybrid search."""

    def __init__(self):
        self.top_k = settings.TOP_K
        self.hybrid_weight_vector = 0.7
        self.hybrid_weight_keyword = 0.3

    def cosine_similarity(self, vec1: list[float], vec2: list[float]) -> float:
        """Calculate cosine similarity between two vectors."""
        if not vec1 or not vec2:
            return 0.0

        vec1_arr = np.array(vec1, dtype=np.float32)
        vec2_arr = np.array(vec2, dtype=np.float32)

        norm1 = np.linalg.norm(vec1_arr)
        norm2 = np.linalg.norm(vec2_arr)

        if norm1 == 0 or norm2 == 0:
            return 0.0

        return float(np.dot(vec1_arr, vec2_arr) / (norm1 * norm2))

    def euclidean_distance(
        self, vec1: list[float], vec2: list[float]
    ) -> float:
        """Calculate euclidean distance between two vectors."""
        if not vec1 or not vec2:
            return float("inf")

        vec1_arr = np.array(vec1, dtype=np.float32)
        vec2_arr = np.array(vec2, dtype=np.float32)

        return float(np.linalg.norm(vec1_arr - vec2_arr))

    def dot_product(self, vec1: list[float], vec2: list[float]) -> float:
        """Calculate dot product between two vectors."""
        if not vec1 or not vec2:
            return 0.0

        vec1_arr = np.array(vec1, dtype=np.float32)
        vec2_arr = np.array(vec2, dtype=np.float32)

        return float(np.dot(vec1_arr, vec2_arr))

    def search_similar_chunks(
        self,
        db: Session,
        document_id: int,
        query_embedding: list[float],
        top_k: int | None = None,
        min_similarity: float = 0.0,
    ) -> list[SearchResult]:
        """Search for document chunks similar to query embedding."""
        top_k = top_k or self.top_k

        chunks = (
            db.query(DocumentChunk)
            .filter(
                DocumentChunk.document_id == document_id,
                DocumentChunk.embedding.isnot(None),
            )
            .all()
        )

        results = []
        for chunk in chunks:
            if not chunk.embedding:
                continue

            similarity = self.cosine_similarity(
                query_embedding, cast(list[float], chunk.embedding)
            )

            if similarity >= min_similarity:
                results.append(SearchResult(chunk=chunk, score=similarity))

        # Sort by similarity score descending
        results.sort(key=lambda x: x.score, reverse=True)

        return results[:top_k]

    def keyword_search(
        self,
        db: Session,
        document_id: int,
        query: str,
        top_k: int | None = None,
    ) -> list[SearchResult]:
        """Search for document chunks using keyword matching (TF-IDF-like)."""
        top_k = top_k or self.top_k

        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .all()
        )

        query_terms = set(query.lower().split())

        results = []
        for chunk in chunks:
            content_lower = chunk.content.lower()
            content_terms = content_lower.split()

            # Calculate term frequency
            term_freq = sum(1 for term in query_terms if term in content_lower)

            # Calculate simple relevance score
            if content_terms:
                # Normalized score based on term matches
                score = term_freq / max(len(query_terms), 1)
                # Boost for exact phrase match
                if query.lower() in content_lower:
                    score += 0.5
            else:
                score = 0.0

            if score > 0:
                results.append(
                    SearchResult(chunk=chunk, score=score, keyword_score=score)
                )

        results.sort(key=lambda x: x.score, reverse=True)
        return results[:top_k]

    def hybrid_search(
        self,
        db: Session,
        document_id: int,
        query: str,
        query_embedding: list[float],
        top_k: int | None = None,
        vector_weight: float | None = None,
        keyword_weight: float | None = None,
    ) -> list[SearchResult]:
        """Perform hybrid search combining vector similarity and
        keyword matching."""
        top_k = top_k or self.top_k
        vector_weight = vector_weight or self.hybrid_weight_vector
        keyword_weight = keyword_weight or self.hybrid_weight_keyword

        # Get vector search results
        vector_results = self.search_similar_chunks(
            db, document_id, query_embedding, top_k=top_k * 2
        )

        # Get keyword search results
        keyword_results = self.keyword_search(
            db, document_id, query, top_k=top_k * 2
        )

        # Combine results
        chunk_scores: dict[int, SearchResult] = {}

        # Add vector scores
        for result in vector_results:
            chunk_id = int(result.chunk.id)  # type: ignore[arg-type]
            if chunk_id not in chunk_scores:
                chunk_scores[chunk_id] = SearchResult(
                    chunk=result.chunk, score=result.score, keyword_score=0.0
                )
            else:
                chunk_scores[chunk_id].score = result.score

        # Add keyword scores
        for result in keyword_results:
            chunk_id = int(result.chunk.id)  # type: ignore[arg-type]
            if chunk_id not in chunk_scores:
                chunk_scores[chunk_id] = SearchResult(
                    chunk=result.chunk,
                    score=0.0,
                    keyword_score=result.keyword_score,
                )
            else:
                chunk_scores[chunk_id].keyword_score = result.keyword_score

        # Calculate combined scores
        for _chunk_id, result in chunk_scores.items():
            # Normalize scores to [0, 1] range
            vec_score = result.score if result.score is not None else 0.0
            kw_score = (
                result.keyword_score
                if result.keyword_score is not None
                else 0.0
            )

            # Combined weighted score
            result.combined_score = (
                vector_weight * vec_score + keyword_weight * kw_score
            )

        # Sort by combined score
        results = sorted(
            chunk_scores.values(), key=lambda x: x.combined_score, reverse=True
        )

        return results[:top_k]

    def rerank_results(
        self,
        results: list[SearchResult],
        query: str,
        method: str = "reciprocal_rank_fusion",
    ) -> list[SearchResult]:
        """Re-rank search results using different methods."""
        if method == "reciprocal_rank_fusion":
            return self._rrf_rerank(results)
        elif method == "cross_encoder":
            return self._cross_encoder_rerank(results, query)
        else:
            return results

    def _rrf_rerank(self, results: list[SearchResult]) -> list[SearchResult]:
        """Re-rank using Reciprocal Rank Fusion."""
        # RRF combines multiple ranking signals
        k = 60  # RRF constant

        for i, result in enumerate(results):
            # RRF score based on position
            rrf_score = 1.0 / (k + i + 1)
            result.combined_score = (
                result.combined_score * 0.5 + rrf_score * 0.5
            )

        results.sort(key=lambda x: x.combined_score, reverse=True)
        return results

    def _cross_encoder_rerank(
        self, results: list[SearchResult], query: str
    ) -> list[SearchResult]:
        """Re-rank using cross-encoder scoring (simplified)."""
        # In production, this would use a cross-encoder model
        # For now, we use a simple relevance boost based on query term overlap

        query_terms = set(query.lower().split())

        for result in results:
            content_lower = result.chunk.content.lower()
            # Calculate term overlap
            overlap = sum(1 for term in query_terms if term in content_lower)
            # Boost score based on overlap
            boost = overlap / max(len(query_terms), 1)
            result.combined_score = result.combined_score * (1 + 0.1 * boost)

        results.sort(key=lambda x: x.combined_score, reverse=True)
        return results

    def batch_search(
        self,
        db: Session,
        document_ids: list[int],
        query_embedding: list[float],
        top_k_per_doc: int | None = None,
    ) -> dict[int, list[SearchResult]]:
        """Search across multiple documents in batch."""
        top_k_per_doc = top_k_per_doc or self.top_k

        results = {}
        for doc_id in document_ids:
            results[doc_id] = self.search_similar_chunks(
                db, doc_id, query_embedding, top_k=top_k_per_doc
            )

        return results

    def get_search_statistics(
        self, db: Session, document_id: int
    ) -> dict[str, Any]:
        """Get statistics about searchable content in a document."""
        chunks = (
            db.query(DocumentChunk)
            .filter(DocumentChunk.document_id == document_id)
            .all()
        )

        chunks_with_embeddings = [c for c in chunks if c.embedding]

        return {
            "total_chunks": len(chunks),
            "chunks_with_embeddings": len(chunks_with_embeddings),
            "embedding_coverage": (
                len(chunks_with_embeddings) / len(chunks) if chunks else 0.0
            ),
            "avg_chunk_length": (
                sum(len(c.content) for c in chunks) / len(chunks)
                if chunks
                else 0
            ),
            "embedding_dimensions": (
                len(chunks_with_embeddings[0].embedding)  # type: ignore[index]
                if chunks_with_embeddings
                else 0
            ),
        }
