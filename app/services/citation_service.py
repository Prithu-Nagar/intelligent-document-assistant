"""Citation service for source citation extraction and formatting."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.models.conversation import ConversationMessage
from app.models.document import Document, DocumentChunk


@dataclass
class Citation:
    """Represents a citation."""

    id: int
    chunk_id: int
    document_id: int
    document_filename: str
    content: str
    start_char: int
    end_char: int
    score: float
    page_number: int | None = None
    section_title: str | None = None


@dataclass
class CitationGroup:
    """Group of citations from the same document."""

    document_id: int
    document_filename: str
    citations: list[Citation]
    total_score: float


class CitationService:
    """Service for citation extraction, formatting, and verification."""

    def __init__(self):
        self.citation_pattern = re.compile(r"\[(\d+)\]")
        self.marker_pattern = re.compile(r"\[(\d+(?:,\s*\d+)*)\]")

    def extract_citations_from_text(self, text: str) -> list[int]:
        """Extract citation numbers from text."""
        matches = self.citation_pattern.findall(text)
        return [int(match) for match in matches]

    def extract_citation_groups_from_text(self, text: str) -> list[list[int]]:
        """Extract citation groups (e.g., [1, 2, 3]) from text."""
        groups = []
        matches = self.marker_pattern.findall(text)
        for match in matches:
            numbers = [int(n.strip()) for n in match.split(",")]
            groups.append(numbers)
        return groups

    def format_citation_markers(
        self, text: str, citations: list[Citation]
    ) -> str:
        """Format citation markers in text based on citation list."""
        if not citations:
            return text

        # Sort citations by start position in document
        sorted_citations = sorted(citations, key=lambda c: c.start_char)
        citation_map = {
            i + 1: citation for i, citation in enumerate(sorted_citations)
        }

        def replace_citation(match: re.Match) -> str:
            numbers = [int(n.strip()) for n in match.group(1).split(",")]
            valid_numbers = [n for n in numbers if n in citation_map]
            if not valid_numbers:
                matched_text: str = match.group(0)
                return matched_text
            return f"[{', '.join(map(str, valid_numbers))}]"

        return self.marker_pattern.sub(replace_citation, text)  # type: ignore[no-any-return]

    def create_citation_from_chunk(
        self,
        chunk: DocumentChunk,
        document: Document,
        score: float,
        page_number: int | None = None,
        section_title: str | None = None,
    ) -> Citation:
        """Create a Citation object from a DocumentChunk."""
        return Citation(
            id=chunk.id,  # type: ignore[arg-type]
            chunk_id=chunk.id,  # type: ignore[arg-type]
            document_id=chunk.document_id,  # type: ignore[arg-type]
            document_filename=document.filename,  # type: ignore[arg-type]
            content=chunk.content,  # type: ignore[arg-type]
            start_char=chunk.start_char or 0,  # type: ignore[arg-type]
            end_char=chunk.end_char or len(chunk.content),  # type: ignore[arg-type]
            score=score,
        )

    def format_citations_for_response(
        self, citations: list[Citation], format_type: str = "numeric"
    ) -> list[Any]:
        """Format citations for API response."""
        if format_type == "numeric":
            return [
                {
                    "id": citation.id,
                    "chunk_id": citation.chunk_id,
                    "document_id": citation.document_id,
                    "document_filename": citation.document_filename,
                    "content": citation.content[:200],
                    "score": citation.score,
                    "start_char": citation.start_char,
                    "end_char": citation.end_char,
                    "page_number": citation.page_number,
                    "section_title": citation.section_title,
                }
                for citation in citations
            ]
        elif format_type == "markdown":
            markdown_results: list[str] = [
                f"[{citation.id}] {citation.document_filename} "
                f"(score: {citation.score:.3f}): {citation.content[:100]}..."
                for citation in citations
            ]
            return markdown_results  # type: ignore[return-value]
        else:
            return [citation.__dict__ for citation in citations]

    def group_citations_by_document(
        self, citations: list[Citation]
    ) -> list[CitationGroup]:
        """Group citations by document for reference tracking."""
        groups: dict[int, CitationGroup] = {}

        for citation in citations:
            if citation.document_id not in groups:
                groups[citation.document_id] = CitationGroup(
                    document_id=citation.document_id,
                    document_filename=citation.document_filename,
                    citations=[],
                    total_score=0.0,
                )

            groups[citation.document_id].citations.append(citation)
            groups[citation.document_id].total_score += citation.score

        # Sort by total score descending
        return sorted(
            groups.values(), key=lambda g: g.total_score, reverse=True
        )

    def verify_citations(
        self, message_content: str, citations: list[Citation]
    ) -> tuple[bool, list[str]]:
        """Verify that citations in message match the provided
        citation list."""
        cited_numbers = self.extract_citations_from_text(message_content)
        provided_numbers = list(range(1, len(citations) + 1))

        missing = set(cited_numbers) - set(provided_numbers)
        unused = set(provided_numbers) - set(cited_numbers)

        issues = []
        if missing:
            issues.append(f"Missing citations: {sorted(missing)}")
        if unused:
            issues.append(f"Unused citations: {sorted(unused)}")

        return len(issues) == 0, issues

    def extract_source_text(self, content: str, citation: Citation) -> str:
        """Extract the exact source text referenced by a citation."""
        if citation.start_char >= 0 and citation.end_char <= len(content):
            return content[citation.start_char : citation.end_char]
        return citation.content

    def create_citation_metadata(
        self, citations: list[Citation], query: str, response: str
    ) -> dict[str, Any]:
        """Create metadata for citation tracking."""
        return {
            "query": query,
            "response": response,
            "timestamp": datetime.now(UTC).isoformat(),
            "citation_count": len(citations),
            "document_count": len({c.document_id for c in citations}),
            "average_score": (
                sum(c.score for c in citations) / len(citations)
                if citations
                else 0.0
            ),
            "citations": [
                {
                    "id": c.id,
                    "chunk_id": c.chunk_id,
                    "document_id": c.document_id,
                    "score": c.score,
                }
                for c in citations
            ],
        }

    async def save_citations_to_message(
        self,
        message: ConversationMessage,
        citations: list[Citation],
        db_session: Session,
    ) -> None:
        """Save citations to a conversation message."""
        message.citations = [  # type: ignore[assignment]
            {
                "id": c.id,
                "chunk_id": c.chunk_id,
                "document_id": c.document_id,
                "document_filename": c.document_filename,
                "content": c.content[:500],
                "score": c.score,
                "start_char": c.start_char,
                "end_char": c.end_char,
                "page_number": c.page_number,
                "section_title": c.section_title,
            }
            for c in citations
        ]
        db_session.add(message)
        db_session.commit()
        db_session.refresh(message)

    def get_citation_by_id(
        self, citations: list[Citation], citation_id: int
    ) -> Citation | None:
        """Get citation by ID."""
        for citation in citations:
            if citation.id == citation_id:
                return citation
        return None
