"""Document schemas."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class DocumentBase(BaseModel):
    filename: str
    file_size: int
    mime_type: str
    metadata: dict[str, Any] | None = None


class DocumentCreate(DocumentBase):
    user_id: int


class DocumentUpdate(BaseModel):
    status: str | None = None
    metadata: dict[str, Any] | None = None


class DocumentResponse(DocumentBase):
    id: int
    user_id: int
    status: str
    created_at: datetime
    processed_at: datetime | None = None

    class Config:
        from_attributes = True


class DocumentChunkBase(BaseModel):
    content: str
    chunk_index: int
    start_char: int | None = None
    end_char: int | None = None
    metadata: dict[str, Any] | None = None


class DocumentChunkCreate(DocumentChunkBase):
    document_id: int


class DocumentChunkResponse(DocumentChunkBase):
    id: int
    document_id: int

    class Config:
        from_attributes = True


class ConversationBase(BaseModel):
    title: str | None = None


class ConversationCreate(ConversationBase):
    document_id: int
    user_id: int


class ConversationResponse(ConversationBase):
    id: int
    user_id: int
    document_id: int
    is_active: bool
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class ConversationMessageBase(BaseModel):
    role: str
    content: str
    citations: dict[str, Any] | None = None


class ConversationMessageCreate(ConversationMessageBase):
    conversation_id: int


class ConversationMessageResponse(ConversationMessageBase):
    id: int
    conversation_id: int
    created_at: datetime

    class Config:
        from_attributes = True


class UploadResponse(BaseModel):
    document_id: int
    filename: str
    status: str
    chunks_created: int


class ChatRequest(BaseModel):
    message: str


class ChatResponse(BaseModel):
    user_message: dict
    assistant_message: dict
