"""Conversation API endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import get_current_active_user
from app.db.session import get_db
from app.models.conversation import Conversation, ConversationMessage
from app.models.document import Document
from app.models.user import User
from app.services.citation_service import Citation, CitationService
from app.services.document_service import DocumentService
from app.services.embedding_service import EmbeddingService
from app.services.llm_service import LLMService
from app.services.vector_search_service import VectorSearchService

router = APIRouter()
embedding_service = EmbeddingService()
document_service = DocumentService()
vector_search_service = VectorSearchService()
llm_service = LLMService()
citation_service = CitationService()
db_dependency = Depends(get_db)
current_user_dependency = Depends(get_current_active_user)


@router.post("/", response_model=dict)
async def create_conversation(
    document_id: int,
    title: str | None = None,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Create a new conversation for a document."""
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

    conversation = Conversation(
        user_id=current_user.id,
        document_id=document_id,
        title=title or f"Conversation about {document.filename}",
    )
    db.add(conversation)
    db.commit()
    db.refresh(conversation)

    return {
        "id": conversation.id,
        "title": conversation.title,
        "document_id": conversation.document_id,
        "created_at": conversation.created_at,
    }


@router.get("/", response_model=list[dict])
async def list_conversations(
    current_user: User = current_user_dependency, db: Session = db_dependency
):
    """List user's conversations."""
    conversations = (
        db.query(Conversation)
        .filter(Conversation.user_id == current_user.id)
        .all()
    )

    return [
        {
            "id": conv.id,
            "title": conv.title,
            "document_id": conv.document_id,
            "is_active": conv.is_active,
            "created_at": conv.created_at,
            "updated_at": conv.updated_at,
        }
        for conv in conversations
    ]


@router.get("/{conversation_id}", response_model=dict)
async def get_conversation(
    conversation_id: int,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Get conversation details with messages."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at)
        .all()
    )

    return {
        "id": conversation.id,
        "title": conversation.title,
        "document_id": conversation.document_id,
        "is_active": conversation.is_active,
        "created_at": conversation.created_at,
        "updated_at": conversation.updated_at,
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": msg.content,
                "citations": msg.citations,
                "created_at": msg.created_at,
            }
            for msg in messages
        ],
    }


@router.post("/{conversation_id}/chat", response_model=dict)
async def chat_with_document(
    conversation_id: int,
    message: str,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Chat with document using RAG."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    if not conversation.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is not active",
        )

    # Save user message
    user_message = ConversationMessage(
        conversation_id=conversation_id, role="user", content=message
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    # Generate query embedding
    query_embedding = await embedding_service.generate_single_embedding(
        message
    )

    # Search for relevant chunks using hybrid search
    document_id = int(conversation.document_id)  # type: ignore[arg-type]
    search_results = vector_search_service.hybrid_search(
        db, document_id, message, query_embedding, top_k=settings.TOP_K
    )

    # Re-rank results
    search_results = vector_search_service.rerank_results(
        search_results, message, method="cross_encoder"
    )

    relevant_chunks = [result.chunk for result in search_results]

    # Construct prompt with context
    context = "\n\n".join([chunk.content for chunk in relevant_chunks])  # type: ignore[misc]
    prompt = (
        "You are an AI assistant that answers questions about documents.\n\n"
        f"Context from the document:\n{context}\n\n"
        f"Question: {message}\n\n"
        "Answer the question based on the context provided. "
        "If the context doesn't contain the answer, say you don't know. "
        "Include citations to the relevant chunks when possible."
    )

    # Generate response using LLM service
    assistant_response = await llm_service.generate_response(
        prompt=prompt,
        context=context,
        question=message,
        max_tokens=(
            settings.MAX_TOKENS if hasattr(settings, "MAX_TOKENS") else 2048
        ),
        temperature=0.7,
    )

    # Save assistant message
    assistant_message = ConversationMessage(
        conversation_id=conversation_id,
        role="assistant",
        content=assistant_response,
        citations=citation_service.format_citations_for_response(
            [
                Citation(
                    id=chunk.id,  # type: ignore[arg-type]
                    chunk_id=chunk.id,  # type: ignore[arg-type]
                    document_id=chunk.document_id,  # type: ignore[arg-type]
                    document_filename=chunk.document.filename,  # type: ignore[arg-type]
                    content=chunk.content,  # type: ignore[arg-type]
                    start_char=chunk.start_char or 0,  # type: ignore[arg-type]
                    end_char=chunk.end_char or len(chunk.content),  # type: ignore[arg-type]
                    score=result.combined_score,
                )
                for chunk, result in zip(
                    relevant_chunks, search_results, strict=False
                )  # noqa: B905
            ]
        ),
    )
    db.add(assistant_message)
    db.commit()
    db.refresh(assistant_message)

    return {
        "user_message": {
            "id": user_message.id,
            "role": user_message.role,
            "content": user_message.content,
            "created_at": user_message.created_at,
        },
        "assistant_message": {
            "id": assistant_message.id,
            "role": assistant_message.role,
            "content": assistant_message.content,
            "citations": assistant_message.citations,
            "created_at": assistant_message.created_at,
        },
    }


@router.post("/{conversation_id}/chat/stream")
async def chat_with_document_stream(
    conversation_id: int,
    message: str,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Chat with document using RAG with streaming response."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    if not conversation.is_active:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Conversation is not active",
        )

    # Save user message
    user_message = ConversationMessage(
        conversation_id=conversation_id, role="user", content=message
    )
    db.add(user_message)
    db.commit()
    db.refresh(user_message)

    # Generate query embedding
    query_embedding = await embedding_service.generate_single_embedding(
        message
    )

    # Search for relevant chunks using hybrid search
    document_id = int(conversation.document_id)  # type: ignore[arg-type]
    search_results = vector_search_service.hybrid_search(
        db, document_id, message, query_embedding, top_k=settings.TOP_K
    )

    # Re-rank results
    search_results = vector_search_service.rerank_results(
        search_results, message, method="cross_encoder"
    )

    relevant_chunks = [result.chunk for result in search_results]

    # Construct prompt with context
    context = "\n\n".join([chunk.content for chunk in relevant_chunks])  # type: ignore[misc]
    prompt = (
        "You are an AI assistant that answers questions about documents.\n\n"
        f"Context from the document:\n{context}\n\n"
        f"Question: {message}\n\n"
        "Answer the question based on the context provided. "
        "If the context doesn't contain the answer, say you don't know. "
        "Include citations to the relevant chunks when possible."
    )

    # Stream response
    async def event_stream():
        citations_data = citation_service.format_citations_for_response(
            [
                Citation(
                    id=chunk.id,  # type: ignore[arg-type]
                    chunk_id=chunk.id,  # type: ignore[arg-type]
                    document_id=chunk.document_id,  # type: ignore[arg-type]
                    document_filename=chunk.document.filename,  # type: ignore[arg-type]
                    content=chunk.content,  # type: ignore[arg-type]
                    start_char=chunk.start_char or 0,  # type: ignore[arg-type]
                    end_char=chunk.end_char or len(chunk.content),  # type: ignore[arg-type]
                    score=result.combined_score,
                )
                for chunk, result in zip(
                    relevant_chunks, search_results, strict=False
                )  # noqa: B905
            ]
        )

        async for chunk in llm_service.generate_stream(
            prompt=prompt,
            context=context,
            question=message,
            max_tokens=(
                settings.MAX_TOKENS
                if hasattr(settings, "MAX_TOKENS")
                else 2048
            ),
            temperature=0.7,
        ):
            yield f"data: {chunk}\n\n"

        # Send citations at the end
        yield f"data: [CITATIONS]{citations_data}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "Content-Type": "text/event-stream",
        },
    )


@router.post("/{conversation_id}/deactivate", response_model=dict)
async def deactivate_conversation(
    conversation_id: int,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Deactivate a conversation (soft delete)."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    conversation.is_active = False  # type: ignore[assignment]
    conversation.updated_at = datetime.now(UTC)  # type: ignore[assignment]
    db.commit()
    db.refresh(conversation)

    return {
        "id": conversation.id,
        "is_active": conversation.is_active,
        "updated_at": conversation.updated_at,
    }


@router.delete("/{conversation_id}", response_model=dict)
async def delete_conversation(
    conversation_id: int,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Permanently delete a conversation and all its messages."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    db.delete(conversation)
    db.commit()

    return {"message": "Conversation deleted successfully"}


@router.get("/{conversation_id}/context", response_model=dict)
async def get_conversation_context(
    conversation_id: int,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Get conversation context with token counting for context window
    management."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at.desc())
        .limit(50)
        .all()
    )

    # Calculate token usage
    total_content = " ".join([msg.content for msg in messages])  # type: ignore[misc]
    token_count = llm_service.estimate_tokens(total_content)

    # Context window management
    max_context_tokens = 4000  # Typical context window
    is_context_full = token_count > max_context_tokens

    return {
        "conversation_id": conversation.id,
        "title": conversation.title,
        "is_active": conversation.is_active,
        "message_count": len(messages),
        "total_tokens": token_count,
        "max_context_tokens": max_context_tokens,
        "is_context_full": is_context_full,
        "messages": [
            {
                "id": msg.id,
                "role": msg.role,
                "content": (
                    msg.content[:200] + "..."
                    if len(msg.content) > 200
                    else msg.content
                ),
                "citations": msg.citations,
                "created_at": msg.created_at,
                "tokens": llm_service.estimate_tokens(msg.content),  # type: ignore[arg-type]
            }
            for msg in reversed(messages)
        ],
    }


@router.post("/{conversation_id}/prune", response_model=dict)
async def prune_conversation(
    conversation_id: int,
    max_messages: int = 10,
    current_user: User = current_user_dependency,
    db: Session = db_dependency,
):
    """Prune old messages to manage context window size."""
    conversation = (
        db.query(Conversation)
        .filter(
            Conversation.id == conversation_id,
            Conversation.user_id == current_user.id,
        )
        .first()
    )

    if not conversation:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found",
        )

    # Get messages ordered by created_at
    messages = (
        db.query(ConversationMessage)
        .filter(ConversationMessage.conversation_id == conversation_id)
        .order_by(ConversationMessage.created_at)
        .all()
    )

    if len(messages) <= max_messages:
        return {
            "message": "No pruning needed",
            "message_count": len(messages),
            "pruned_count": 0,
        }

    # Keep the first message (usually system/context) and the last
    # max_messages-1
    messages_to_keep = [messages[0]] + messages[-(max_messages - 1) :]
    messages_to_delete = [
        msg for msg in messages if msg not in messages_to_keep
    ]

    # Delete old messages
    for msg in messages_to_delete:
        db.delete(msg)

    db.commit()

    return {
        "message": f"Pruned {len(messages_to_delete)} old messages",
        "message_count": len(messages_to_keep),
        "pruned_count": len(messages_to_delete),
        "remaining_messages": [msg.id for msg in messages_to_keep],
    }


def search_relevant_chunks(
    document_id: int, query_embedding: list[float], top_k: int = 5
) -> list:
    """Search for relevant document chunks using vector similarity."""
    from app.db.session import SessionLocal

    db = SessionLocal()
    try:
        results = vector_search_service.search_similar_chunks(
            db, document_id, query_embedding, top_k=top_k
        )
        return [result.chunk for result in results]
    finally:
        db.close()
