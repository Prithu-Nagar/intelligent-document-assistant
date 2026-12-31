"""Document ingestion service."""

from __future__ import annotations

import hashlib
import os
import uuid
from datetime import datetime
from pathlib import Path

import PyPDF2
from docx import Document as DocxDocument
from fastapi import HTTPException, UploadFile, status

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.document import Document, DocumentChunk, DocumentStatus
from app.services.embedding_service import EmbeddingService


class DocumentService:
    def __init__(self):
        self.upload_dir = Path(settings.UPLOAD_DIR)
        self.upload_dir.mkdir(parents=True, exist_ok=True)
        self.embedding_service = EmbeddingService()

    def validate_file(self, file: UploadFile) -> None:
        """Validate uploaded file."""
        # Check file size
        if file.size and file.size > settings.MAX_FILE_SIZE_MB * 1024 * 1024:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=(
                    f"File size exceeds {settings.MAX_FILE_SIZE_MB}MB limit"
                ),
            )

        # Check file type
        allowed_types = {
            "application/pdf",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            "text/plain",
            "text/markdown",
        }
        if file.content_type not in allowed_types:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported file type: {file.content_type}",
            )

    def save_file(self, file: UploadFile, user_id: int) -> tuple[Path, str]:
        """Save uploaded file to disk."""
        # Generate unique filename
        file_ext = Path(file.filename or "unknown").suffix
        unique_filename = f"{uuid.uuid4()}{file_ext}"
        file_path = self.upload_dir / unique_filename

        # Save file
        with open(file_path, "wb") as buffer:
            content = file.file.read()
            buffer.write(content)

        # Calculate file hash for integrity
        file_hash = hashlib.sha256(content).hexdigest()

        return file_path, file_hash

    def parse_document(self, file_path: Path, mime_type: str) -> str:
        """Extract text from document based on type."""
        if mime_type == "application/pdf":
            return self._parse_pdf(file_path)
        elif (
            mime_type == "application/vnd.openxmlformats-officedocument."
            "wordprocessingml.document"
        ):
            return self._parse_docx(file_path)
        elif mime_type in ["text/plain", "text/markdown"]:
            return self._parse_text(file_path)
        else:
            raise ValueError(f"Unsupported mime type: {mime_type}")

    def _parse_pdf(self, file_path: Path) -> str:
        """Extract text from PDF."""
        text = ""
        with open(file_path, "rb") as file:
            reader = PyPDF2.PdfReader(file)
            for page in reader.pages:
                text += page.extract_text() + "\n"
        return text

    def _parse_docx(self, file_path: Path) -> str:
        """Extract text from DOCX."""
        doc = DocxDocument(file_path)  # type: ignore[arg-type]
        text = ""
        for paragraph in doc.paragraphs:
            text += paragraph.text + "\n"
        return text

    def _parse_text(self, file_path: Path) -> str:
        """Extract text from plain text file."""
        with open(file_path, encoding="utf-8") as file:
            return file.read()

    def chunk_text(
        self,
        text: str,
        chunk_size: int | None = None,
        chunk_overlap: int | None = None,
    ) -> list[str]:
        """Split text into chunks with overlap."""
        chunk_size = chunk_size or settings.CHUNK_SIZE
        chunk_overlap = chunk_overlap or settings.CHUNK_OVERLAP

        if len(text) <= chunk_size:
            return [text]

        chunks = []
        start = 0

        while start < len(text):
            end = start + chunk_size

            # Try to break at sentence boundary
            if end < len(text):
                # Look for sentence ending near the chunk boundary
                for i in range(end, max(start, end - 100), -1):
                    if text[i] in ".!?":
                        end = i + 1
                        break

            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)

            start = end - chunk_overlap

        return chunks

    def create_document_record(
        self,
        filename: str,
        file_path: Path,
        file_size: int,
        mime_type: str,
        user_id: int,
        metadata: dict | None = None,
    ) -> Document:
        """Create document database record."""
        db = SessionLocal()
        try:
            document = Document(
                user_id=user_id,
                filename=filename,
                file_path=str(file_path),
                file_size=file_size,
                mime_type=mime_type,
                status=DocumentStatus.processing,
                metadata=metadata or {},
            )
            db.add(document)
            db.commit()
            db.refresh(document)
            return document
        finally:
            db.close()

    def update_document_status(
        self,
        document_id: int,
        status: DocumentStatus,
        processed_at: datetime | None = None,
    ) -> None:
        """Update document processing status."""
        db = SessionLocal()
        try:
            document = (
                db.query(Document).filter(Document.id == document_id).first()
            )
            if document:
                document.status = status  # type: ignore[assignment]
                if processed_at:
                    document.processed_at = processed_at  # type: ignore[assignment]
                db.commit()
        finally:
            db.close()

    def create_chunks(
        self, document_id: int, chunks: list[str]
    ) -> list[DocumentChunk]:
        """Create document chunks in database."""
        db = SessionLocal()
        try:
            document_chunks = []
            for i, chunk_content in enumerate(chunks):
                chunk = DocumentChunk(
                    document_id=document_id,
                    content=chunk_content,
                    chunk_index=i,
                    start_char=0,  # Could be calculated if needed
                    end_char=len(chunk_content),
                    metadata={"chunk_index": i},
                )
                db.add(chunk)
                document_chunks.append(chunk)

            db.commit()
            for chunk in document_chunks:
                db.refresh(chunk)
            return document_chunks
        finally:
            db.close()

    async def process_document(
        self, file: UploadFile, user_id: int, metadata: dict | None = None
    ) -> dict:
        """Process a document end-to-end: upload, parse, chunk, embed,
        store."""
        try:
            # Validate file
            self.validate_file(file)

            # Save file
            file_path, file_hash = self.save_file(file, user_id)

            # Parse document
            text = self.parse_document(file_path, file.content_type or "")

            # Create document record
            document = self.create_document_record(
                filename=file.filename or "unknown",
                file_path=file_path,
                file_size=os.path.getsize(file_path),
                mime_type=file.content_type or "application/octet-stream",
                user_id=user_id,
                metadata={"file_hash": file_hash, **(metadata or {})},
            )

            # Chunk text
            chunks = self.chunk_text(text)

            # Create chunk records
            document_chunks = self.create_chunks(document.id, chunks)  # type: ignore[arg-type]

            # Generate embeddings
            chunk_texts = [chunk.content for chunk in document_chunks]
            embeddings = await self.embedding_service.generate_embeddings(
                chunk_texts
            )

            # Update chunks with embeddings
            db = SessionLocal()
            try:
                for chunk, embedding in zip(
                    document_chunks, embeddings, strict=False
                ):
                    chunk.embedding = embedding
                db.commit()
            finally:
                db.close()

            # Update document status
            self.update_document_status(document.id, DocumentStatus.processed)  # type: ignore[arg-type]

            return {
                "document_id": document.id,
                "filename": document.filename,
                "status": document.status,
                "chunks_created": len(document_chunks),
                "embeddings_generated": len(embeddings),
            }

        except Exception as e:  # noqa: BLE001
            # Update document status to failed
            if "document" in locals():
                self.update_document_status(document.id, DocumentStatus.failed)  # type: ignore[arg-type]
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(f"Document processing failed: {e!s}"),
            ) from e
