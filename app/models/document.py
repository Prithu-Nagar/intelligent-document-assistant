"""Document models."""

from __future__ import annotations

from datetime import UTC, datetime
from enum import StrEnum

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    JSON,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.db.base import Base


class DocumentStatus(StrEnum):
    uploaded = "uploaded"
    processing = "processing"
    processed = "processed"
    failed = "failed"


class Document(Base):
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )
    filename = Column(String(255), nullable=False)
    file_path = Column(String(500), nullable=False)
    file_size = Column(Integer, nullable=False)
    mime_type = Column(String(100), nullable=False)
    status = Column(
        String(20), default=DocumentStatus.uploaded, nullable=False
    )
    doc_metadata = Column(JSON, nullable=True, name="metadata")
    created_at = Column(
        DateTime, default=lambda: datetime.now(UTC), nullable=False
    )
    processed_at = Column(DateTime, nullable=True)

    user = relationship("User", back_populates="documents")
    chunks = relationship(
        "DocumentChunk",
        back_populates="document",
        cascade="all, delete-orphan",
    )
    conversations = relationship(
        "Conversation", back_populates="document", cascade="all, delete-orphan"
    )

    __table_args__ = (Index("ix_documents_user_status", "user_id", "status"),)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(
        Integer, ForeignKey("documents.id"), nullable=False, index=True
    )
    content = Column(Text, nullable=False)
    chunk_index = Column(Integer, nullable=False)
    start_char = Column(Integer, nullable=True)
    end_char = Column(Integer, nullable=True)
    doc_metadata = Column(JSON, nullable=True, name="metadata")
    embedding = Column(
        Vector(1536), nullable=True
    )  # pgvector column (1536-dim OpenAI embedding)

    document = relationship("Document", back_populates="chunks")

    __table_args__ = (Index("ix_chunks_document", "document_id"),)
