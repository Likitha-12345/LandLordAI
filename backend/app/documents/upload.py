"""Secure document upload workflow: validate -> encrypt -> store in GridFS -> persist metadata."""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, Optional

from pymongo.database import Database

from app.config import get_settings
from app.database import collections
from app.documents.encryption import compute_sha256, encrypt_bytes
from app.models.document_models import (
    build_document_metadata,
    generate_document_id,
    serialize_document,
)
from app.security.validation import PDF_MIME, validate_uploaded_file

logger = logging.getLogger(__name__)


def _count_pdf_pages_safe(content: bytes, mime_type: str) -> Optional[int]:
    """Best-effort PDF page count without logging document content."""
    if mime_type != PDF_MIME:
        return None
    try:
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(content))
        return len(reader.pages)
    except Exception:
        return None


def process_and_store_upload(
    *,
    db: Database,
    storage: Any,
    user_id: str,
    raw_filename: Optional[str],
    content_type: Optional[str],
    content: bytes,
    ocr_enabled: bool = False,
    language: str = "en",
) -> Dict[str, Any]:
    """Validate, encrypt (AES-256-GCM), persist to GridFS, and create metadata record."""
    settings = get_settings()
    validated = validate_uploaded_file(
        raw_filename=raw_filename,
        content_type=content_type,
        content=content,
        max_size_bytes=settings.max_upload_size_bytes,
    )

    document_id = generate_document_id()
    sha256_hash = compute_sha256(validated.content)
    pages = _count_pdf_pages_safe(validated.content, validated.mime_type)

    # Encrypt original bytes before writing to GridFS; bind ciphertext to document_id via AAD
    encrypted_bytes = encrypt_bytes(validated.content, associated_data=document_id)

    gridfs_file_id = storage.upload_bytes(
        filename=f"{document_id}.enc",
        data=encrypted_bytes,
        metadata={
            "document_id": document_id,
            "user_id": user_id,
            "mime_type": validated.mime_type,
            "encryption": "AES-256-GCM",
            "encrypted_size": len(encrypted_bytes),
        },
    )

    doc_record = build_document_metadata(
        document_id=document_id,
        user_id=user_id,
        filename=validated.filename,
        mime_type=validated.mime_type,
        file_size=validated.size_bytes,
        gridfs_file_id=gridfs_file_id,
        sha256_hash=sha256_hash,
        retention_hours=settings.retention_hours,
        pages=pages,
        ocr_enabled=ocr_enabled,
        language=(language or "en").strip()[:16],
    )

    try:
        db[collections.DOCUMENTS].insert_one(doc_record)
    except Exception:
        # Avoid orphaned encrypted GridFS blobs if metadata persistence fails
        try:
            storage.delete_file(gridfs_file_id)
        except Exception:
            logger.error("Failed to roll back GridFS file after metadata insert error.")
        raise

    logger.info("Stored encrypted document %s (%d bytes).", document_id, validated.size_bytes)
    return serialize_document(doc_record)
