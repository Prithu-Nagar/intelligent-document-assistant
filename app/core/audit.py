"""Audit logging utilities."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.orm import Session

from app.db.session import SessionLocal

logger = logging.getLogger(__name__)


def audit_log(
    action: str,
    user_id: int | None = None,
    resource_type: str | None = None,
    resource_id: str | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    success: bool = True,
    details: dict[str, Any] | None = None,
    db: Session | None = None,
) -> None:
    """
    Log an audit event.

    Args:
        action: The action performed (e.g., 'user_login', 'document_upload')
        user_id: ID of the user performing the action
        resource_type: Type of resource affected (e.g., 'document',
        'conversation')
        resource_id: ID of the resource affected
        ip_address: Client IP address
        user_agent: Client user agent
        success: Whether the action succeeded
        details: Additional details about the action
        db: Database session (optional, will create one if not provided)
    """
    if db is None:
        db = SessionLocal()
        close_db = True
    else:
        close_db = False

    try:
        audit_entry = {
            "timestamp": datetime.now(UTC).isoformat(),
            "action": action,
            "user_id": user_id,
            "resource_type": resource_type,
            "resource_id": resource_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "success": success,
            "details": details or {},
        }

        # Log to file/console
        logger.info(f"AUDIT: {json.dumps(audit_entry)}")

        # Optionally store in database (if audit table exists)
        # This would require an AuditLog model - for now we just log

    except Exception as e:  # noqa: BLE001
        logger.error(f"Failed to write audit log: {e}")
    finally:
        if close_db:
            db.close()


def audit_user_login(
    user_id: int,
    ip_address: str,
    user_agent: str,
    success: bool = True,
    failure_reason: str | None = None,
    db: Session | None = None,
) -> None:
    """Log user login attempt."""
    audit_log(
        action="user_login",
        user_id=user_id,
        ip_address=ip_address,
        user_agent=user_agent,
        success=success,
        details={"failure_reason": failure_reason} if failure_reason else None,
        db=db,
    )


def audit_document_upload(
    user_id: int,
    document_id: int,
    filename: str,
    file_size: int,
    ip_address: str,
    success: bool = True,
    db: Session | None = None,
) -> None:
    """Log document upload."""
    audit_log(
        action="document_upload",
        user_id=user_id,
        resource_type="document",
        resource_id=str(document_id),
        ip_address=ip_address,
        success=success,
        details={"filename": filename, "file_size": file_size},
        db=db,
    )


def audit_document_delete(
    user_id: int,
    document_id: int,
    filename: str,
    ip_address: str,
    success: bool = True,
    db: Session | None = None,
) -> None:
    """Log document deletion."""
    audit_log(
        action="document_delete",
        user_id=user_id,
        resource_type="document",
        resource_id=str(document_id),
        ip_address=ip_address,
        success=success,
        details={"filename": filename},
        db=db,
    )


def audit_conversation_create(
    user_id: int,
    conversation_id: int,
    document_id: int,
    ip_address: str,
    success: bool = True,
    db: Session | None = None,
) -> None:
    """Log conversation creation."""
    audit_log(
        action="conversation_create",
        user_id=user_id,
        resource_type="conversation",
        resource_id=str(conversation_id),
        ip_address=ip_address,
        success=success,
        details={"document_id": document_id},
        db=db,
    )


def audit_chat_message(
    user_id: int,
    conversation_id: int,
    message_id: int,
    ip_address: str,
    success: bool = True,
    db: Session | None = None,
) -> None:
    """Log chat message."""
    audit_log(
        action="chat_message",
        user_id=user_id,
        resource_type="conversation",
        resource_id=str(conversation_id),
        ip_address=ip_address,
        success=success,
        details={"message_id": message_id},
        db=db,
    )


def audit_file_access(
    user_id: int,
    document_id: int,
    action: str,  # 'view', 'download', 'chat'
    ip_address: str,
    success: bool = True,
    db: Session | None = None,
) -> None:
    """Log file access."""
    audit_log(
        action=f"file_{action}",
        user_id=user_id,
        resource_type="document",
        resource_id=str(document_id),
        ip_address=ip_address,
        success=success,
        db=db,
    )
