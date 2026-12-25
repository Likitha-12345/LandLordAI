"""Document management routes: upload, list, details, decrypted download, and delete."""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List
from urllib.parse import quote

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import StreamingResponse
from pymongo import DESCENDING
from pymongo.database import Database

from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.database import collections
from app.database.mongodb import get_db
from app.documents.encryption import EncryptionError, decrypt_bytes
from app.documents.storage import StorageNotFoundError, get_storage
from app.documents.upload import process_and_store_upload
from app.models.document_models import serialize_document, utc_now
from app.retention.cleanup import delete_document_artifacts
from app.schemas.document import (
    DeleteDocumentResponse,
    DocumentOut,
    UploadDocumentResponse,
)
from app.security.limiter import limiter
from app.security.permissions import get_owned_document_or_404
from app.security.validation import sanitize_filename, validate_document_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/documents", tags=["Documents"])


@router.post(
    "/upload",
    response_model=UploadDocumentResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("20/minute")
async def upload_document(
    request: Request,
    file: UploadFile = File(...),
    ocr_enabled: bool = Form(default=False),
    language: str = Form(default="en"),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> UploadDocumentResponse:
    """Upload, validate, AES-256-GCM encrypt, and store a PDF/DOCX contract in GridFS."""
    settings = get_settings()
    # Read at most max_size + 1 bytes to reject oversized payloads early in memory
    raw_content = await file.read(settings.max_upload_size_bytes + 1)

    doc = process_and_store_upload(
        db=db,
        storage=storage,
        user_id=current_user["user_id"],
        raw_filename=file.filename,
        content_type=file.content_type,
        content=raw_content,
        ocr_enabled=ocr_enabled,
        language=language,
    )
    return UploadDocumentResponse(
        document_id=doc["document_id"],
        filename=doc["filename"],
        status=doc["status"],
        is_scanned=doc["is_scanned"],
        expires_at=doc["expires_at"],
        document=DocumentOut(**doc),
    )


@router.get("", response_model=List[DocumentOut])
def list_documents(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[DocumentOut]:
    """List all active documents owned by the authenticated user."""
    cursor = (
        db[collections.DOCUMENTS]
        .find(
            {
                "user_id": current_user["user_id"],
                "status": {"$ne": "deletion_pending"},
                "$or": [
                    {"expires_at": {"$gt": utc_now()}},
                    {"expires_at": {"$exists": False}},
                ],
            }
        )
        .sort("upload_date", DESCENDING)
    )
    return [DocumentOut(**serialize_document(doc)) for doc in cursor]


@router.get("/{document_id}", response_model=DocumentOut)
def get_document(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> DocumentOut:
    """Retrieve metadata for a single document owned by the authenticated user."""
    doc_id = validate_document_id(document_id)
    doc = get_owned_document_or_404(db, doc_id, current_user["user_id"])
    return DocumentOut(**serialize_document(doc))


@router.get("/{document_id}/download")
def download_document(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> StreamingResponse:
    """Decrypt and stream the original uploaded contract to its verified owner."""
    doc_id = validate_document_id(document_id)
    doc = get_owned_document_or_404(db, doc_id, current_user["user_id"])

    gridfs_file_id = doc.get("gridfs_file_id")
    if not gridfs_file_id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Stored file reference not found.",
        )

    try:
        encrypted_bytes = storage.download_bytes(gridfs_file_id)
        plaintext = decrypt_bytes(encrypted_bytes, associated_data=doc_id)
    except StorageNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Original file is no longer available in storage.",
        ) from exc
    except EncryptionError as exc:
        logger.error("Integrity/decryption failure for document %s.", doc_id)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to decrypt the requested document.",
        ) from exc

    safe_name = sanitize_filename(doc.get("filename"))
    encoded_name = quote(safe_name)
    headers = {
        "Content-Disposition": f"attachment; filename=\"{safe_name}\"; filename*=UTF-8''{encoded_name}",
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
        "Content-Length": str(len(plaintext)),
    }
    return StreamingResponse(
        io.BytesIO(plaintext),
        media_type=doc.get("mime_type", "application/octet-stream"),
        headers=headers,
    )


@router.delete("/{document_id}", response_model=DeleteDocumentResponse)
def delete_document(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> DeleteDocumentResponse:
    """Delete an owned document and all associated artifacts (GridFS, DB, vectors)."""
    doc_id = validate_document_id(document_id)
    doc = get_owned_document_or_404(
        db,
        doc_id,
        current_user["user_id"],
        allow_deletion_pending=True,
    )

    result = delete_document_artifacts(
        db=db,
        storage=storage,
        document_id=doc_id,
        reason="user_requested",
        existing_doc=doc,
    )
    if result["deleted"]:
        message = "Document and all associated data deleted permanently."
    else:
        message = (
            "Document has been removed from view; remaining cleanup steps are queued for retry."
        )

    return DeleteDocumentResponse(
        document_id=doc_id,
        deleted=result["deleted"],
        status=result["status"],
        message=message,
    )
