"""Embedding generation service."""

from __future__ import annotations

import asyncio
from enum import StrEnum

import httpx
import numpy as np
import tiktoken
from openai import AsyncOpenAI

from app.core.config import settings
from app.core.redis import redis_client


class EmbeddingProvider(StrEnum):
    OPENAI = "openai"
    OLLAMA = "ollama"
    MOCK = "mock"


class EmbeddingService:
    def __init__(self):
        self.provider = EmbeddingProvider(settings.LLM_PROVIDER)
        self.model = settings.EMBEDDING_MODEL
        self.dimensions = (
            1536 if self.model == "text-embedding-3-small" else 3072
        )
        self.max_tokens = 8191

        if self.provider == EmbeddingProvider.OPENAI:
            try:
                self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            except Exception:  # noqa: BLE001
                self.provider = EmbeddingProvider.MOCK
                self.client = None
            self.encoding = tiktoken.encoding_for_model("gpt-4o-mini")
        elif self.provider == EmbeddingProvider.OLLAMA:
            self.client = httpx.AsyncClient(base_url="http://localhost:11434")
        else:
            self.client = None
            # MOCK provider doesn't need a client

    async def generate_embeddings(
        self, texts: list[str], batch_size: int = 100
    ) -> list[list[float]]:
        """Generate embeddings for a list of texts."""
        if not texts:
            return []

        if self.provider == EmbeddingProvider.MOCK:
            return self._generate_mock_embeddings(texts)

        # Check cache first
        cached_embeddings = await self._get_cached_embeddings(texts)
        uncached_texts = []
        uncached_indices = []

        for i, text in enumerate(texts):
            if text in cached_embeddings:
                cached_embeddings[text] = cached_embeddings[text]
            else:
                uncached_texts.append(text)
                uncached_indices.append(i)

        # Generate embeddings for uncached texts
        if uncached_texts:
            new_embeddings = await self._generate_new_embeddings(
                uncached_texts, batch_size
            )

            # Cache new embeddings
            for text, embedding in zip(
                uncached_texts, new_embeddings, strict=False
            ):
                await self._cache_embedding(text, embedding)

            # Merge cached and new embeddings
            for idx, embedding in zip(
                uncached_indices, new_embeddings, strict=False
            ):
                cached_embeddings[texts[idx]] = embedding

        # Return in original order
        return [cached_embeddings[text] for text in texts]

    async def _generate_new_embeddings(
        self, texts: list[str], batch_size: int
    ) -> list[list[float]]:
        """Generate embeddings for texts in batches."""
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i : i + batch_size]

            if self.provider == EmbeddingProvider.OPENAI:
                response = await self.client.embeddings.create(
                    input=batch, model=self.model
                )
                batch_embeddings = [data.embedding for data in response.data]
            elif self.provider == EmbeddingProvider.OLLAMA:
                batch_embeddings = []
                for text in batch:
                    response = await self.client.post(
                        "/api/embeddings",
                        json={"model": self.model, "prompt": text},
                    )
                    batch_embeddings.append(response.json()["embedding"])

            all_embeddings.extend(batch_embeddings)

            # Rate limiting - small delay between batches
            if i + batch_size < len(texts):
                await asyncio.sleep(0.1)

        return all_embeddings

    def _generate_mock_embeddings(self, texts: list[str]) -> list[list[float]]:
        """Generate mock embeddings for testing."""
        embeddings = []
        for text in texts:
            # Deterministic mock embedding based on text hash
            hash_val = hash(text) % 1000000
            np.random.seed(hash_val)
            embedding = np.random.randn(self.dimensions).tolist()
            embeddings.append(embedding)
        return embeddings

    async def _get_cached_embeddings(
        self, texts: list[str]
    ) -> dict[str, list[float]]:
        """Get embeddings from Redis cache."""
        if not redis_client:
            return {}

        cached = {}
        pipe = redis_client.pipeline()
        for text in texts:
            pipe.get(f"embedding:{hash(text)}")

        results = await pipe.execute()
        for text, result in zip(texts, results, strict=False):
            if result:
                cached[text] = np.frombuffer(result, dtype=np.float32).tolist()

        return cached

    async def _cache_embedding(
        self, text: str, embedding: list[float]
    ) -> None:
        """Cache embedding in Redis."""
        if not redis_client:
            return

        # Cache for 24 hours
        await redis_client.setex(
            f"embedding:{hash(text)}",
            86400,
            np.array(embedding, dtype=np.float32).tobytes(),
        )

    async def generate_single_embedding(self, text: str) -> list[float]:
        """Generate embedding for a single text."""
        embeddings = await self.generate_embeddings([text])
        return embeddings[0]

    async def close(self) -> None:  # type: ignore[no-untyped-def]
        """Close client connections."""
        if self.provider == EmbeddingProvider.OPENAI:
            await self.client.close()  # type: ignore[union-attr]
        elif self.provider == EmbeddingProvider.OLLAMA:
            await self.client.aclose()  # type: ignore[union-attr]
