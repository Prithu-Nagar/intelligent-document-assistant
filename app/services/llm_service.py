"""LLM service for RAG generation."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator
from enum import StrEnum
from typing import Any

import httpx
from openai import AsyncOpenAI

from app.core.config import settings


class LLMProvider(StrEnum):
    OPENAI = "openai"
    OLLAMA = "ollama"
    MOCK = "mock"


class LLMService:
    """Service for LLM-based generation with streaming support."""

    def __init__(self):
        self.provider = LLMProvider(settings.LLM_PROVIDER)
        self.model = settings.LLM_MODEL
        self.max_tokens = 2048
        self.temperature = 0.7

        if self.provider == LLMProvider.OPENAI:
            try:
                self.client = AsyncOpenAI(api_key=settings.OPENAI_API_KEY)
            except Exception:  # noqa: BLE001
                self.provider = LLMProvider.MOCK
                self.client = None
        elif self.provider == LLMProvider.OLLAMA:
            self.client = httpx.AsyncClient(base_url="http://localhost:11434")
        else:
            self.client = None

    async def generate_response(
        self,
        prompt: str,
        context: str,
        question: str,
        max_tokens: int | None = None,
        temperature: float | None = None,
        stream: bool = False,
    ) -> str:
        """Generate a response from the LLM."""
        max_tokens = max_tokens or self.max_tokens
        temperature = temperature or self.temperature

        full_prompt = self._construct_rag_prompt(prompt, context, question)

        if self.provider == LLMProvider.MOCK:
            return self._generate_mock_response(context, question)

        if stream:
            # Streaming is handled by generate_stream
            return await self._generate_non_streaming(
                full_prompt, max_tokens, temperature
            )

        return await self._generate_non_streaming(
            full_prompt, max_tokens, temperature
        )

    async def _generate_non_streaming(
        self, prompt: str, max_tokens: int, temperature: float
    ) -> str:
        """Generate non-streaming response."""
        if self.provider == LLMProvider.OPENAI:
            try:
                response = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": prompt}],
                    max_tokens=max_tokens,
                    temperature=temperature,
                )
                content = response.choices[0].message.content
                return content if content is not None else ""
            except Exception as e:  # noqa: BLE001
                return f"Error generating response: {e!s}"

        elif self.provider == LLMProvider.OLLAMA:
            try:
                response = await self.client.post(
                    "/api/generate",
                    json={
                        "model": self.model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens,
                        },
                    },
                )
                response_json: dict[str, Any] = response.json()
                response_text: str = response_json.get("response", "")
                return response_text
            except Exception as e:  # noqa: BLE001
                return f"Error generating response: {e!s}"

        return self._generate_mock_response("", "")

    async def generate_stream(
        self,
        prompt: str,
        context: str,
        question: str,
        max_tokens: int | None = None,
        temperature: float | None = None,
    ) -> AsyncGenerator[str, None]:
        """Generate streaming response."""
        max_tokens = max_tokens or self.max_tokens
        temperature = temperature or self.temperature

        full_prompt = self._construct_rag_prompt(prompt, context, question)

        if self.provider == LLMProvider.MOCK:
            # Simulate streaming with mock response
            mock_response = self._generate_mock_response(context, question)
            for chunk in self._chunk_text(mock_response, 50):
                yield chunk
                await asyncio.sleep(0.05)
            return

        if self.provider == LLMProvider.OPENAI:
            try:
                stream = await self.client.chat.completions.create(
                    model=self.model,
                    messages=[{"role": "user", "content": full_prompt}],
                    max_tokens=max_tokens,
                    temperature=temperature,
                    stream=True,
                )
                async for chunk in stream:
                    if chunk.choices[0].delta.content:
                        yield chunk.choices[0].delta.content
            except Exception as e:  # noqa: BLE001
                yield f"Error: {e!s}"

        elif self.provider == LLMProvider.OLLAMA:
            try:
                async with self.client.stream(
                    "POST",
                    "/api/generate",
                    json={
                        "model": self.model,
                        "prompt": full_prompt,
                        "stream": True,
                        "options": {
                            "temperature": temperature,
                            "num_predict": max_tokens,
                        },
                    },
                ) as response:
                    async for line in response.aiter_lines():
                        if line:
                            import json

                            data = json.loads(line)
                            if "response" in data:
                                yield data["response"]
            except Exception as e:  # noqa: BLE001
                yield f"Error: {e!s}"

    def _construct_rag_prompt(
        self, system_prompt: str, context: str, question: str
    ) -> str:
        """Construct RAG prompt with context and question."""
        return (
            f"""{system_prompt}

Context from the document:
{context}

Question: {question}

Answer the question based on the context provided. If the context doesn't """
            "contain the answer, say you don't know. Include citations to the "
            "relevant chunks when possible."
        )

    def _generate_mock_response(self, context: str, question: str) -> str:
        """Generate mock response for testing."""
        if not context:
            return (
                "Based on the document, I don't have enough context to "
                f"answer: {question}"
            )

        # Extract first sentence from context as mock answer
        first_sentence = (
            context.split(".")[0] if "." in context else context[:100]
        )
        return (
            "Based on the document, here's the answer to "
            f"'{question}': {first_sentence}. [Mock response - LLM "
            "integration needed]"
        )

    def _chunk_text(self, text: str, chunk_size: int) -> list[str]:
        """Split text into chunks for streaming simulation."""
        chunks = []
        for i in range(0, len(text), chunk_size):
            chunks.append(text[i : i + chunk_size])
        return chunks

    def estimate_tokens(self, text: str) -> int:
        """Estimate token count for text."""
        # Rough estimation: 1 token ≈ 4 characters
        return len(text) // 4

    def truncate_context(
        self, context: str, max_context_tokens: int = 3000
    ) -> str:
        """Truncate context to fit within token limit."""
        estimated_tokens = self.estimate_tokens(context)
        if estimated_tokens <= max_context_tokens:
            return context

        # Truncate to fit
        max_chars = max_context_tokens * 4
        if len(context) > max_chars:
            # Try to truncate at sentence boundary
            truncated = context[:max_chars]
            last_period = truncated.rfind(".")
            if last_period > max_chars // 2:
                truncated = truncated[: last_period + 1]
            return truncated + "\n[Context truncated...]"

        return context

    def format_citations(
        self, chunks: list[dict[str, Any]]
    ) -> list[dict[str, Any]]:
        """Format chunks as citations."""
        citations = []
        for i, chunk in enumerate(chunks, 1):
            citations.append(
                {
                    "id": i,
                    "chunk_id": chunk.get("id"),
                    "content": chunk.get("content", "")[:200],
                    "score": chunk.get("score", 0.0),
                }
            )
        return citations

    async def close(self) -> None:  # type: ignore[no-untyped-def]
        """Close client connections."""
        if self.provider == LLMProvider.OPENAI and self.client:
            await self.client.close()
        elif self.provider == LLMProvider.OLLAMA and self.client:
            await self.client.aclose()
