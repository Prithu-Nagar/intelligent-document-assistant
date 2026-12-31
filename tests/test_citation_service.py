from unittest.mock import Mock

import pytest

from app.services.citation_service import (
    Citation,
    CitationGroup,
    CitationService,
)


@pytest.fixture
def citation_service():
    return CitationService()


def test_citation_creation():
    citation = Citation(
        id=1,
        chunk_id=1,
        document_id=1,
        document_filename="test.pdf",
        content="Test citation content",
        start_char=0,
        end_char=100,
        score=0.95,
        page_number=1,
    )

    assert citation.id == 1
    assert citation.document_filename == "test.pdf"
    assert citation.score == 0.95


def test_citation_group_creation():
    citations = [
        Citation(1, 1, 1, "doc1.pdf", "content1", 0, 10, 0.9, 1),
        Citation(2, 2, 1, "doc1.pdf", "content2", 0, 10, 0.8, 2),
    ]

    group = CitationGroup(1, "doc1.pdf", citations, 1.7)
    assert group.document_filename == "doc1.pdf"
    assert len(group.citations) == 2
    assert group.citations[0].score == 0.9


def test_extract_citations():
    service = CitationService()

    text = "This is a test [1] with citations [2] and more [1] citations."
    citations = service.extract_citations_from_text(text)

    assert 1 in citations
    assert 2 in citations
    # Method returns all matches including duplicates
    assert len(citations) == 3  # [1, 2, 1]


def test_format_citations_for_response_numeric():
    service = CitationService()

    citations = [
        Citation(1, 1, 1, "doc1.pdf", "content1", 0, 10, 0.9, 1),
        Citation(2, 2, 2, "doc2.pdf", "content2", 0, 10, 0.8, 1),
    ]

    formatted = service.format_citations_for_response(citations, "numeric")
    assert formatted[0]["id"] == 1
    assert formatted[1]["id"] == 2


def test_format_citations_for_response_markdown():
    service = CitationService()

    citations = [Citation(1, 1, 1, "doc1.pdf", "content1", 0, 10, 0.9, 1)]

    formatted = service.format_citations_for_response(citations, "markdown")
    assert "doc1.pdf" in formatted[0]
    assert "content1" in formatted[0]


def test_verify_citations():
    service = CitationService()

    response_text = "This cites [1] and [2] but not [3]."
    available = [
        Citation(1, 1, 1, "doc1.pdf", "content1", 0, 10, 0.9, 1),
        Citation(2, 2, 1, "doc1.pdf", "content2", 0, 10, 0.8, 2),
    ]

    _, issues = service.verify_citations(response_text, available)

    assert "3" in issues[0].split(": ")[1]


def test_group_citations_by_document():
    service = CitationService()

    citations = [
        Citation(1, 1, 1, "doc1.pdf", "content1", 0, 10, 0.9, 1),
        Citation(2, 2, 1, "doc1.pdf", "content2", 0, 10, 0.8, 2),
        Citation(3, 3, 2, "doc2.pdf", "content3", 0, 10, 0.7, 1),
    ]

    groups = service.group_citations_by_document(citations)

    assert len(groups) == 2
    assert groups[0].document_filename == "doc1.pdf"
    assert groups[1].document_filename == "doc2.pdf"
    assert len(groups[0].citations) == 2
    assert len(groups[1].citations) == 1


def test_extract_source_text():
    service = CitationService()

    content = "This is a test citation content with some text."
    citation = Citation(1, 1, 1, "doc1.pdf", content, 0, 10, 0.9, 1)
    extracted = service.extract_source_text(content, citation)

    assert extracted == content[:10]


def test_create_citation_from_chunk():
    service = CitationService()

    # Mock chunk and document
    mock_chunk = Mock()
    mock_chunk.id = 1
    mock_chunk.document_id = 1
    mock_chunk.content = "Test content"
    mock_chunk.start_char = 0
    mock_chunk.end_char = 100

    mock_doc = Mock()
    mock_doc.filename = "test.pdf"

    citation = service.create_citation_from_chunk(mock_chunk, mock_doc, 0.95)

    assert citation.id == 1
    assert citation.document_filename == "test.pdf"
    assert citation.score == 0.95
