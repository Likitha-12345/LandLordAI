"""FastAPI routes for universal chat document upload, multi-document RAG, and conversation cleanup."""

from __future__ import annotations

import io
import logging
import os
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, status
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.ai.analysis.llm_client import GroqClientError, GroqLLMClient
from app.ai.extraction import (
    CSV_MIME,
    DOCX_MIME,
    JPEG_MIME,
    MD_MIME,
    PDF_MIME,
    PNG_MIME,
    PPTX_MIME,
    TXT_MIME,
    XLSX_MIME,
    DocumentExtractionError,
    extract_any_document,
    infer_file_type,
)
from app.ai.rag.embeddings import EmbeddingError, SentenceTransformerEmbedder
from app.ai.rag.retrieval import answer_across_documents, index_universal_chunks
from app.ai.rag.vectorstore import ChromaVectorStore, VectorStoreError, get_vectorstore
from app.ai.schemas.chatbot_schemas import (
    ChatDocumentSummary,
    ChatUploadedDocumentItem,
    ChatUploadResponse,
    MultiDocumentChatRequest,
    MultiDocumentChatResponse,
)
from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.database import collections
from app.database.mongodb import get_db
from app.documents.encryption import compute_sha256, decrypt_bytes, encrypt_bytes, encrypt_text
from app.documents.storage import StorageNotFoundError, get_storage
from app.models.document_models import (
    build_document_metadata,
    generate_document_id,
    utc_now,
)
from app.retention.cleanup import delete_document_artifacts
from app.security.limiter import limiter
from app.security.permissions import get_owned_document_or_404
from app.security.validation import sanitize_filename, validate_document_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/chat", tags=["Universal RAG Chat"])

_CHAT_ALLOWED_EXT_MIME: Dict[str, str] = {
    ".pdf": PDF_MIME,
    ".docx": DOCX_MIME,
    ".txt": TXT_MIME,
    ".md": MD_MIME,
    ".markdown": MD_MIME,
    ".csv": CSV_MIME,
    ".xlsx": XLSX_MIME,
    ".pptx": PPTX_MIME,
    ".png": PNG_MIME,
    ".jpg": JPEG_MIME,
    ".jpeg": JPEG_MIME,
}

_OOXML_REQUIRED_MEMBER = {
    ".docx": "word/document.xml",
    ".xlsx": "xl/workbook.xml",
    ".pptx": "ppt/presentation.xml",
}

# Shared lazily constructed defaults (tests can override via dependency helpers or monkeypatch)
_shared_llm: Optional[GroqLLMClient] = None
_shared_embedder: Optional[SentenceTransformerEmbedder] = None
_shared_vectorstore: Optional[ChromaVectorStore] = None


def get_chat_ai_components() -> tuple[GroqLLMClient, SentenceTransformerEmbedder, ChromaVectorStore]:
    """Return shared LLM, embedder, and ChromaDB instances (reusing Member 3 defaults)."""
    global _shared_llm, _shared_embedder, _shared_vectorstore
    from app.ai_integration.service import get_ai_provider

    active = get_ai_provider()
    service = getattr(active, "service", None)
    if service is not None:
        return service.llm_client, service.embedder, service.vectorstore

    if _shared_llm is None:
        _shared_llm = GroqLLMClient()
    if _shared_embedder is None:
        _shared_embedder = SentenceTransformerEmbedder()
    if _shared_vectorstore is None:
        _shared_vectorstore = get_vectorstore()
    return _shared_llm, _shared_embedder, _shared_vectorstore


def _max_doc_bytes() -> int:
    raw = os.getenv("MAX_DOCUMENT_SIZE_MB", str(get_settings().max_upload_size_mb))
    try:
        mb = max(1, min(50, int(raw)))
    except ValueError:
        mb = 10
    return mb * 1024 * 1024


def _max_chat_files() -> int:
    raw = os.getenv("MAX_CHAT_UPLOAD_FILES", "5")
    try:
        return max(1, min(15, int(raw)))
    except ValueError:
        return 5


def _iso(val: Any) -> Optional[str]:
    if isinstance(val, datetime):
        if val.tzinfo is None:
            val = val.replace(tzinfo=timezone.utc)
        return val.isoformat()
    return str(val) if val is not None else None


def _validate_universal_file(
    raw_filename: Optional[str],
    content_type: Optional[str],
    content: bytes,
    max_size_bytes: int,
) -> tuple[str, str, str]:
    """Validate extension, size, and binary signature for all 10 chat-upload formats."""
    if not content:
        raise ValueError("Uploaded file is empty.")
    if len(content) > max_size_bytes:
        raise ValueError(f"File exceeds the {max_size_bytes // (1024 * 1024)} MB per-file limit.")

    safe_name = sanitize_filename(raw_filename)
    ext = Path(safe_name).suffix.lower()
    if ext not in _CHAT_ALLOWED_EXT_MIME:
        raise ValueError(
            "Unsupported format. Allowed: PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, JPG."
        )

    if ext == ".pdf":
        if not content.lstrip()[:5] == b"%PDF-" and not content[:5] == b"%PDF-":
            raise ValueError("Invalid PDF file signature.")
    elif ext in _OOXML_REQUIRED_MEMBER:
        if len(content) < 4 or content[:4] not in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
            raise ValueError(f"Invalid {ext.upper().lstrip('.')} archive signature.")
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                names = set(zf.namelist())
                required = _OOXML_REQUIRED_MEMBER[ext]
                if "[Content_Types].xml" not in names or required not in names:
                    raise ValueError(f"Archive is not a valid {ext.upper().lstrip('.')} file.")
                total_uncompressed = sum(info.file_size for info in zf.infolist())
                if total_uncompressed > 100 * 1024 * 1024:
                    raise ValueError("Uncompressed document exceeds safety limit.")
                if len(content) > 0 and total_uncompressed / len(content) > 200:
                    raise ValueError("Archive compression ratio exceeds safety limit.")
        except zipfile.BadZipFile as exc:
            raise ValueError(f"Corrupted {ext.upper().lstrip('.')} archive.") from exc
    elif ext == ".png":
        if not content.startswith(b"\x89PNG\r\n\x1a\n"):
            raise ValueError("Invalid PNG image signature.")
    elif ext in (".jpg", ".jpeg"):
        if not content.startswith(b"\xff\xd8\xff"):
            raise ValueError("Invalid JPEG image signature.")
    elif ext in (".txt", ".md", ".markdown", ".csv"):
        if b"\x00" in content[:4096]:
            raise ValueError("File appears to be binary rather than text/CSV.")

    _ = content_type
    canonical_mime = _CHAT_ALLOWED_EXT_MIME[ext]
    short_type = infer_file_type(canonical_mime, safe_name) or ext.lstrip(".")
    return safe_name, canonical_mime, short_type


def ensure_document_indexed(
    *,
    db: Database,
    storage: Any,
    doc: Dict[str, Any],
    user_id: str,
    embedder: SentenceTransformerEmbedder,
    vectorstore: ChromaVectorStore,
) -> int:
    """Ensure an owned document is indexed with user_id metadata in ChromaDB (skip duplicates)."""
    doc_id = doc["document_id"]
    if vectorstore.has_document(doc_id, user_id=user_id):
        return int(doc.get("indexed_chunks") or 0)

    try:
        encrypted = storage.download_bytes(doc["gridfs_file_id"])
        raw_bytes = decrypt_bytes(encrypted, associated_data=doc_id)
    except Exception:
        logger.warning("Could not decrypt document %s for on-demand indexing.", doc_id)
        return 0

    parsed = extract_any_document(
        raw_bytes,
        doc.get("mime_type", ""),
        filename=doc.get("filename", ""),
        ocr_enabled=bool(doc.get("ocr_used", False)),
        auto_ocr=True,
    )
    count = index_universal_chunks(
        vectorstore=vectorstore,
        embedder=embedder,
        document_id=doc_id,
        units=parsed["units"],
        filename=doc.get("filename", doc_id),
        file_type=parsed["file_type"],
        user_id=user_id,
        skip_if_indexed=True,
    )
    if count > 0:
        db[collections.DOCUMENTS].update_one(
            {"document_id": doc_id},
            {"$set": {"indexed_chunks": count, "file_type": parsed["file_type"]}},
        )
    return count


@router.get("/documents", response_model=List[ChatDocumentSummary])
def list_chat_documents(
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[ChatDocumentSummary]:
    """List all active documents owned by the authenticated user for RAG chat."""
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
    items: List[ChatDocumentSummary] = []
    for doc in cursor:
        ftype = doc.get("file_type") or infer_file_type(doc.get("mime_type", ""), doc.get("filename", "")) or "pdf"
        items.append(
            ChatDocumentSummary(
                document_id=doc["document_id"],
                filename=doc["filename"],
                document_type=doc.get("document_type", "Document"),
                file_type=ftype,
                file_size=int(doc.get("file_size") or 0),
                mime_type=doc.get("mime_type", ""),
                pages=doc.get("pages"),
                ocr_used=bool(doc.get("ocr_used", False)),
                status=doc.get("status", "uploaded"),
                indexed_chunks=int(doc.get("indexed_chunks") or 0),
                upload_date=_iso(doc.get("upload_date")),
                expires_at=_iso(doc.get("expires_at")),
            )
        )
    return items


@router.post("/upload", response_model=ChatUploadResponse, status_code=status.HTTP_201_CREATED)
@limiter.limit("15/minute")
async def upload_chat_documents(
    request: Request,
    files: List[UploadFile] = File(...),
    language: str = Form(default="en"),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> ChatUploadResponse:
    """Upload, encrypt, extract, embed, and index one or more documents directly in chat."""
    max_files = _max_chat_files()
    if not files:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Please attach at least one file.")
    if len(files) > max_files:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"You can upload up to {max_files} files per request.",
        )

    settings = get_settings()
    max_file_bytes = _max_doc_bytes()
    max_total_bytes = max_file_bytes * max_files
    running_total = 0

    _, embedder, vectorstore = get_chat_ai_components()
    results: List[ChatUploadedDocumentItem] = []

    for upload in files:
        raw_name = upload.filename or "document"
        raw_bytes = await upload.read(max_file_bytes + 1)
        running_total += len(raw_bytes)
        if running_total > max_total_bytes:
            results.append(
                ChatUploadedDocumentItem(
                    filename=sanitize_filename(raw_name),
                    file_size=len(raw_bytes),
                    status="failed",
                    error="Combined upload size exceeds request limit.",
                )
            )
            continue

        try:
            safe_name, mime_type, short_type = _validate_universal_file(
                raw_name,
                upload.content_type,
                raw_bytes,
                max_file_bytes,
            )
        except ValueError as exc:
            results.append(
                ChatUploadedDocumentItem(
                    filename=sanitize_filename(raw_name),
                    file_size=len(raw_bytes),
                    status="failed",
                    error=str(exc),
                )
            )
            continue

        try:
            parsed = extract_any_document(
                raw_bytes,
                mime_type,
                filename=safe_name,
                ocr_enabled=short_type in ("png", "jpg"),
                auto_ocr=True,
            )
            extracted = parsed["extracted"]
            units = parsed["units"]
        except DocumentExtractionError as exc:
            results.append(
                ChatUploadedDocumentItem(
                    filename=safe_name,
                    file_type=short_type,
                    file_size=len(raw_bytes),
                    status="failed",
                    error=str(exc),
                )
            )
            continue

        # Store original bytes encrypted with AES-256-GCM in GridFS (reusing Member 2 security!)
        doc_id = generate_document_id()
        sha256_hash = compute_sha256(raw_bytes)
        encrypted_bytes = encrypt_bytes(raw_bytes, associated_data=doc_id)
        gridfs_file_id = storage.upload_bytes(
            filename=f"{doc_id}.enc",
            data=encrypted_bytes,
            metadata={
                "document_id": doc_id,
                "user_id": current_user["user_id"],
                "mime_type": mime_type,
                "file_type": short_type,
                "encryption": "AES-256-GCM",
                "encrypted_size": len(encrypted_bytes),
            },
        )

        doc_record = build_document_metadata(
            document_id=doc_id,
            user_id=current_user["user_id"],
            filename=safe_name,
            mime_type=mime_type,
            file_size=len(raw_bytes),
            gridfs_file_id=gridfs_file_id,
            sha256_hash=sha256_hash,
            retention_hours=settings.retention_hours,
            pages=extracted.total_pages,
            ocr_enabled=extracted.ocr_used,
            language=(language or "en").strip()[:16],
        )
        doc_record["file_type"] = short_type
        doc_record["status"] = "indexing"
        doc_record["processing_status"] = "indexing"
        doc_record["indexed_chunks"] = 0
        db[collections.DOCUMENTS].insert_one(doc_record)

        # Encrypt extracted text in MongoDB
        encrypted_text_blob = encrypt_text(extracted.combined_text, associated_data=f"{doc_id}:text")
        db[collections.EXTRACTED_TEXT].update_one(
            {"document_id": doc_id},
            {
                "$set": {
                    "document_id": doc_id,
                    "user_id": current_user["user_id"],
                    "encrypted_text": encrypted_text_blob,
                    "char_count": len(extracted.combined_text),
                    "pages": extracted.total_pages,
                    "ocr_used": extracted.ocr_used,
                    "updated_at": utc_now(),
                }
            },
            upsert=True,
        )

        try:
            chunk_count = index_universal_chunks(
                vectorstore=vectorstore,
                embedder=embedder,
                document_id=doc_id,
                units=units,
                filename=safe_name,
                file_type=short_type,
                user_id=current_user["user_id"],
            )
            db[collections.DOCUMENTS].update_one(
                {"document_id": doc_id},
                {
                    "$set": {
                        "status": "completed",
                        "processing_status": "completed",
                        "indexed_chunks": chunk_count,
                    }
                },
            )
            results.append(
                ChatUploadedDocumentItem(
                    document_id=doc_id,
                    filename=safe_name,
                    file_type=short_type,
                    file_size=len(raw_bytes),
                    status="ready",
                    indexed_chunks=chunk_count,
                    pages=extracted.total_pages,
                    ocr_used=extracted.ocr_used,
                    expires_at=_iso(doc_record["expires_at"]),
                )
            )
        except (EmbeddingError, VectorStoreError) as exc:
            logger.warning("Indexing failed for chat upload %s (%s).", doc_id, type(exc).__name__)
            db[collections.DOCUMENTS].update_one(
                {"document_id": doc_id},
                {"$set": {"status": "failed", "processing_status": "failed"}},
            )
            results.append(
                ChatUploadedDocumentItem(
                    document_id=doc_id,
                    filename=safe_name,
                    file_type=short_type,
                    file_size=len(raw_bytes),
                    status="failed",
                    pages=extracted.total_pages,
                    ocr_used=extracted.ocr_used,
                    error="Document was saved, but vector indexing failed. Please retry later.",
                )
            )

    uploaded_count = sum(1 for item in results if item.status == "ready")
    failed_count = len(results) - uploaded_count
    return ChatUploadResponse(
        uploaded_count=uploaded_count,
        failed_count=failed_count,
        documents=results,
    )


@router.post("/multi-document", response_model=MultiDocumentChatResponse)
@limiter.limit("30/minute")
def chat_across_documents(
    request: Request,
    payload: MultiDocumentChatRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> MultiDocumentChatResponse:
    """Answer a question strictly across one or more owned documents with citations."""
    user_id = current_user["user_id"]
    validated_ids = [validate_document_id(did) for did in payload.document_ids]

    llm_client, embedder, vectorstore = get_chat_ai_components()
    for did in validated_ids:
        doc = get_owned_document_or_404(db, did, user_id)
        try:
            ensure_document_indexed(
                db=db,
                storage=storage,
                doc=doc,
                user_id=user_id,
                embedder=embedder,
                vectorstore=vectorstore,
            )
        except (DocumentExtractionError, EmbeddingError, VectorStoreError, StorageNotFoundError):
            logger.warning("On-demand indexing skipped for %s.", did)

    conv_id = (payload.conversation_id or f"CONV-{uuid4().hex[:12].upper()}").strip()
    history_cursor = (
        db[collections.CHAT_HISTORY]
        .find(
            {"conversation_id": conv_id, "user_id": user_id},
            {"_id": 0, "question": 1, "answer": 1, "created_at": 1},
        )
        .sort("created_at", ASCENDING)
        .limit(12)
    )
    history = list(history_cursor)

    try:
        reply = answer_across_documents(
            vectorstore=vectorstore,
            embedder=embedder,
            llm_client=llm_client,
            document_ids=validated_ids,
            user_id=user_id,
            question=payload.question,
            language=payload.language,
            history=history,
        )
    except (GroqClientError, EmbeddingError, VectorStoreError) as exc:
        logger.warning("Multi-document RAG failed for user %s (%s).", user_id, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI chat service failed to answer your question. Please try again.",
        ) from exc

    now = utc_now()
    db[collections.CHAT_HISTORY].insert_one(
        {
            "message_id": f"MSG-{uuid4().hex[:12].upper()}",
            "conversation_id": conv_id,
            "document_id": validated_ids[0] if len(validated_ids) == 1 else conv_id,
            "document_ids": validated_ids,
            "user_id": user_id,
            "question": payload.question,
            "answer": reply["answer"],
            "source": reply["source"],
            "citations": reply["citations"],
            "rag_chunks": reply["rag_chunks"],
            "language": payload.language,
            "created_at": now,
        }
    )
    _upsert_conversation_metadata(
        db,
        conversation_id=conv_id,
        user_id=user_id,
        document_ids=validated_ids,
        language=payload.language,
        first_question=payload.question,
        now=now,
        increment_messages=2,
    )

    return MultiDocumentChatResponse(
        conversation_id=conv_id,
        document_ids=validated_ids,
        question=payload.question,
        answer=reply["answer"],
        source=reply["source"],
        citations=reply["citations"],
        rag_chunks=reply["rag_chunks"],
        not_found_in_document=reply["not_found_in_document"],
        language=payload.language,
        created_at=now.isoformat(),
    )


@router.delete("/documents/{document_id}")
def delete_chat_document(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> JSONResponse:
    """Delete an owned chat document, its GridFS binary, metadata, history, and ChromaDB vectors."""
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
        reason="user_requested_from_chat",
        existing_doc=doc,
    )
    return JSONResponse(
        content={
            "document_id": doc_id,
            "deleted": bool(result["deleted"]),
            "status": result["status"],
            "message": (
                "Document and associated vectors deleted permanently."
                if result["deleted"]
                else "Document removed from view; remaining cleanup queued for retry."
            ),
        }
    )


@router.delete("/{document_id}/history")
def clear_document_chat_history(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Clear stored chat history for an owned document."""
    doc_id = validate_document_id(document_id)
    get_owned_document_or_404(db, doc_id, current_user["user_id"])
    res = db[collections.CHAT_HISTORY].delete_many(
        {"document_id": doc_id, "user_id": current_user["user_id"]}
    )
    return {"cleared": True, "deleted_count": res.deleted_count}


@router.delete("/conversations/{conversation_id}")
def clear_conversation_history(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Delete a conversation owned by the current user along with all its messages."""
    conv_id = validate_document_id(conversation_id)
    user_id = current_user["user_id"]
    conv = db[collections.CHAT_CONVERSATIONS].find_one(
        {"conversation_id": conv_id, "user_id": user_id},
        {"_id": 1},
    )
    msg_res = db[collections.CHAT_HISTORY].delete_many(
        {"conversation_id": conv_id, "user_id": user_id}
    )
    conv_res = db[collections.CHAT_CONVERSATIONS].delete_one(
        {"conversation_id": conv_id, "user_id": user_id}
    )
    if not conv and msg_res.deleted_count == 0 and conv_res.deleted_count == 0:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Conversation not found.",
        )
    return {
        "cleared": True,
        "deleted": True,
        "conversation_id": conv_id,
        "deleted_count": msg_res.deleted_count,
    }


class ConversationCreateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str = Field(default="", max_length=120)
    document_ids: List[str] = Field(default_factory=list, max_length=20)
    language: str = Field(default="auto", min_length=2, max_length=16)


class ConversationUpdateRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: Optional[str] = Field(default=None, min_length=1, max_length=120)
    language: Optional[str] = Field(default=None, min_length=2, max_length=16)
    document_ids: Optional[List[str]] = Field(default=None, max_length=20)


class ConversationMessageRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="auto", min_length=2, max_length=16)
    document_ids: Optional[List[str]] = Field(default=None, max_length=20)

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned


def _auto_title_from_question(question: str) -> str:
    cleaned = " ".join((question or "").split()).strip()
    if not cleaned:
        return "New Conversation"
    return cleaned[:58].rstrip() + ("..." if len(cleaned) > 58 else "")


def _serialize_conversation(conv: Dict[str, Any], db: Database) -> Dict[str, Any]:
    doc_ids = list(conv.get("document_ids") or [])
    doc_names: List[str] = []
    if doc_ids:
        cursor = db[collections.DOCUMENTS].find(
            {"document_id": {"$in": doc_ids}, "user_id": conv.get("user_id")},
            {"_id": 0, "document_id": 1, "filename": 1},
        )
        name_map = {d["document_id"]: d["filename"] for d in cursor}
        doc_names = [name_map[did] for did in doc_ids if did in name_map]
    return {
        "conversation_id": conv["conversation_id"],
        "title": conv.get("title") or "New Conversation",
        "document_ids": doc_ids,
        "document_names": doc_names,
        "language": conv.get("language", "auto"),
        "message_count": int(conv.get("message_count") or 0),
        "created_at": _iso(conv.get("created_at")),
        "updated_at": _iso(conv.get("updated_at")),
    }


def _upsert_conversation_metadata(
    db: Database,
    *,
    conversation_id: str,
    user_id: str,
    document_ids: List[str],
    language: str,
    first_question: str,
    now: datetime,
    increment_messages: int = 2,
) -> Dict[str, Any]:
    existing = db[collections.CHAT_CONVERSATIONS].find_one(
        {"conversation_id": conversation_id, "user_id": user_id}
    )
    if existing:
        updates: Dict[str, Any] = {
            "updated_at": now,
            "document_ids": document_ids,
            "language": language,
        }
        if (existing.get("title") or "").strip().lower() in ("", "new conversation") and first_question:
            updates["title"] = _auto_title_from_question(first_question)
        db[collections.CHAT_CONVERSATIONS].update_one(
            {"conversation_id": conversation_id, "user_id": user_id},
            {"$set": updates, "$inc": {"message_count": increment_messages}},
        )
        return db[collections.CHAT_CONVERSATIONS].find_one(
            {"conversation_id": conversation_id, "user_id": user_id}
        ) or existing

    record = {
        "conversation_id": conversation_id,
        "user_id": user_id,
        "title": _auto_title_from_question(first_question),
        "document_ids": document_ids,
        "language": language,
        "message_count": increment_messages,
        "created_at": now,
        "updated_at": now,
    }
    db[collections.CHAT_CONVERSATIONS].insert_one(record)
    return record


@router.get("/conversations")
def list_conversations(
    q: Optional[str] = Query(default=None, max_length=120),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[Dict[str, Any]]:
    """List persistent conversations owned by the authenticated user (supports search ?q=)."""
    query: Dict[str, Any] = {"user_id": current_user["user_id"]}
    if q and q.strip():
        import re

        query["title"] = {"$regex": re.escape(q.strip()), "$options": "i"}
    cursor = db[collections.CHAT_CONVERSATIONS].find(query).sort("updated_at", DESCENDING).limit(100)
    return [_serialize_conversation(conv, db) for conv in cursor]


@router.post("/conversations", status_code=status.HTTP_201_CREATED)
def create_conversation(
    payload: ConversationCreateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Create a new persistent conversation owned by the authenticated user."""
    user_id = current_user["user_id"]
    validated_ids = [validate_document_id(did) for did in dict.fromkeys(payload.document_ids)]
    for did in validated_ids:
        get_owned_document_or_404(db, did, user_id)

    now = utc_now()
    conv_id = f"CONV-{uuid4().hex[:12].upper()}"
    record = {
        "conversation_id": conv_id,
        "user_id": user_id,
        "title": (payload.title or "").strip() or "New Conversation",
        "document_ids": validated_ids,
        "language": payload.language or "auto",
        "message_count": 0,
        "created_at": now,
        "updated_at": now,
    }
    db[collections.CHAT_CONVERSATIONS].insert_one(record)
    return _serialize_conversation(record, db)


@router.get("/conversations/{conversation_id}")
def get_conversation_detail(
    conversation_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Return conversation metadata and chronological messages (strict ownership check)."""
    conv_id = validate_document_id(conversation_id)
    user_id = current_user["user_id"]
    conv = db[collections.CHAT_CONVERSATIONS].find_one(
        {"conversation_id": conv_id, "user_id": user_id}
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    rows = list(
        db[collections.CHAT_HISTORY]
        .find({"conversation_id": conv_id, "user_id": user_id})
        .sort("created_at", ASCENDING)
    )
    messages: List[Dict[str, Any]] = []
    for idx, row in enumerate(rows):
        ts = _iso(row.get("created_at"))
        msg_base = row.get("message_id") or f"MSG-{idx + 1}"
        # Support both paired turn documents (question+answer) and single-role messages
        if "role" in row and "content" in row:
            messages.append(
                {
                    "message_id": msg_base,
                    "conversation_id": conv_id,
                    "role": str(row["role"]).upper(),
                    "content": row["content"],
                    "source": row.get("source"),
                    "citations": list(row.get("citations") or []),
                    "rag_chunks": list(row.get("rag_chunks") or []),
                    "language": row.get("language", "auto"),
                    "created_at": ts,
                }
            )
        else:
            messages.append(
                {
                    "message_id": f"{msg_base}-U",
                    "conversation_id": conv_id,
                    "role": "USER",
                    "content": row.get("question", ""),
                    "source": None,
                    "citations": [],
                    "rag_chunks": [],
                    "language": row.get("language", "auto"),
                    "created_at": ts,
                }
            )
            messages.append(
                {
                    "message_id": f"{msg_base}-A",
                    "conversation_id": conv_id,
                    "role": "ASSISTANT",
                    "content": row.get("answer", ""),
                    "source": row.get("source"),
                    "citations": list(row.get("citations") or []),
                    "rag_chunks": list(row.get("rag_chunks") or []),
                    "language": row.get("language", "auto"),
                    "created_at": ts,
                }
            )

    data = _serialize_conversation(conv, db)
    data["messages"] = messages
    return data


@router.patch("/conversations/{conversation_id}")
def update_conversation(
    conversation_id: str,
    payload: ConversationUpdateRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Rename or update language/documents for an owned conversation."""
    conv_id = validate_document_id(conversation_id)
    user_id = current_user["user_id"]
    conv = db[collections.CHAT_CONVERSATIONS].find_one(
        {"conversation_id": conv_id, "user_id": user_id}
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    updates: Dict[str, Any] = {"updated_at": utc_now()}
    if payload.title is not None:
        cleaned = payload.title.strip()
        if not cleaned:
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Title cannot be empty.")
        updates["title"] = cleaned
    if payload.language is not None:
        updates["language"] = payload.language.strip()
    if payload.document_ids is not None:
        validated = [validate_document_id(d) for d in dict.fromkeys(payload.document_ids)]
        for did in validated:
            get_owned_document_or_404(db, did, user_id)
        updates["document_ids"] = validated

    db[collections.CHAT_CONVERSATIONS].update_one(
        {"conversation_id": conv_id, "user_id": user_id},
        {"$set": updates},
    )
    updated = db[collections.CHAT_CONVERSATIONS].find_one(
        {"conversation_id": conv_id, "user_id": user_id}
    )
    return _serialize_conversation(updated or conv, db)


@router.post("/conversations/{conversation_id}/messages", response_model=MultiDocumentChatResponse)
@limiter.limit("30/minute")
def post_conversation_message(
    request: Request,
    conversation_id: str,
    payload: ConversationMessageRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> MultiDocumentChatResponse:
    """Append a question to an existing owned conversation and return a grounded RAG reply."""
    conv_id = validate_document_id(conversation_id)
    user_id = current_user["user_id"]
    conv = db[collections.CHAT_CONVERSATIONS].find_one(
        {"conversation_id": conv_id, "user_id": user_id}
    )
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    doc_ids = payload.document_ids if payload.document_ids else list(conv.get("document_ids") or [])
    if not doc_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one document for this conversation.",
        )

    sub_payload = MultiDocumentChatRequest(
        document_ids=doc_ids,
        question=payload.question,
        language=payload.language or conv.get("language") or "auto",
        conversation_id=conv_id,
    )
    return chat_across_documents(
        request=request,
        payload=sub_payload,
        current_user=current_user,
        db=db,
        storage=storage,
    )
