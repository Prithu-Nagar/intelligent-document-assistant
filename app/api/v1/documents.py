"""Document API endpoints."""

from __future__ import annotations

import os

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    UploadFile,
    status,
)
from sqlalchemy.orm import Session

from app.core.security import get_current_active_user
from app.db.session import get_db
from app.models.document import Document
from app.models.user import User
from app.services.document_service import DocumentService
from app.services.embedding_service import EmbeddingService

router = APIRouter()
document_service = DocumentService()
embedding_service = EmbeddingService()
current_user_dependency = Depends(get_current_active_user)
db_dependency = Depends(get_db)
file_default = File(...)
metadata_default = Form(None)


@router.post("/upload", response_model=dict)
async def upload_document(
    file: UploadFile = file_default,
    metadata: str | None = metadata_default,
    current_user: User = current_user_dependency,
):
    """Upload and process a document."""
    # Parse metadata JSON string if provided
    metadata_dict = {}
    if metadata:
        try:
            import json

            metadata_dict = json.loads(metadata)
        except json.JSONDecodeError:
            metadata_dict = {}

    # Process document end-to-end
    result = await document_service.process_document(
        file=file,
        user_id=int(current_user.id),  # type: ignore[arg-type]  # Column[int] -> int
        metadata=metadata_dict,  # type: ignore[arg-type]
    )

    return result


@router.get("/", response_model=list[dict])
async def list_documents(
    current_user: User = current_user_dependency, db: Session = db_dependency
):
    """List user's documents."""
    documents = (
        db.query(Document).filter(Document.user_id == current_user.id).all()
    )

    return [
        {
            "id": doc.id,
            "filename": doc.filename,
            "status": doc.status,
            "created_at": doc.created_at,
            "file_size": doc.file_size,
        }
        for doc in documents
    ]


@router.get("/{document_id}", response_model=dict)
async def get_document(
    document_id: int,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Get document details."""
    document = (
        db.query(Document)
        .filter(
            Document.id == document_id, Document.user_id == current_user.id
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found"
        )

    return {
        "id": document.id,
        "filename": document.filename,
        "status": document.status,
        "created_at": document.created_at,
        "processed_at": document.processed_at,
        "file_size": document.file_size,
        "mime_type": document.mime_type,
        "metadata": document.doc_metadata,
    }


@router.delete("/{document_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_document(
    document_id: int,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Delete a document."""
    document = (
        db.query(Document)
        .filter(
            Document.id == document_id, Document.user_id == current_user.id
        )
        .first()
    )

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND, detail="Document not found"
        )

    db.delete(document)
    db.commit()

    # Delete file from disk
    if os.path.exists(document.file_path):
        os.remove(document.file_path)
