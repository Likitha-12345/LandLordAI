"""Data-record builder helpers for MongoDB documents."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional
from uuid import uuid4


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


def generate_user_id() -> str:
    return f"USR-{uuid4().hex[:12].upper()}"


def generate_document_id() -> str:
    return f"DOC-{uuid4().hex[:12].upper()}"


def generate_log_id() -> str:
    return f"DEL-{uuid4().hex[:12].upper()}"


def infer_document_type(filename: str) -> str:
    lower = filename.lower()
    if "lease" in lower and "commercial" in lower:
        return "Commercial Lease"
    if "lease" in lower or "rental" in lower:
        return "Residential Lease Agreement"
    if "nda" in lower or "disclosure" in lower:
        return "Non-Disclosure Agreement"
    if "service" in lower or "vendor" in lower:
        return "Service Agreement"
    if "employ" in lower:
        return "Employment Agreement"
    return "Contract / Agreement"


def build_user_doc(name: str, email: str, password_hash: str) -> Dict[str, Any]:
    now = utc_now()
    return {
        "user_id": generate_user_id(),
        "name": name.strip(),
        "email": email.strip().lower(),
        "password_hash": password_hash,
        "created_at": now,
        "updated_at": now,
        "is_active": True,
        "preferred_language": "en",
    }


def build_document_metadata(
    *,
    document_id: str,
    user_id: str,
    filename: str,
    mime_type: str,
    file_size: int,
    gridfs_file_id: str,
    sha256_hash: str,
    retention_hours: int,
    pages: Optional[int] = None,
    ocr_enabled: bool = False,
    language: str = "en",
) -> Dict[str, Any]:
    now = utc_now()
    expires_at = now + timedelta(hours=retention_hours)
    return {
        "document_id": document_id,
        "user_id": user_id,
        "filename": filename,
        "document_type": infer_document_type(filename),
        "mime_type": mime_type,
        "file_size": file_size,
        "gridfs_file_id": gridfs_file_id,
        "sha256": sha256_hash,
        "pages": pages,
        "is_scanned": bool(ocr_enabled),
        "ocr_used": bool(ocr_enabled),
        "preferred_language": language,
        "upload_date": now,
        "uploaded_at": now,
        "expires_at": expires_at,
        "status": "uploaded",
        "processing_status": "uploaded",
        "encryption_status": "Encrypted at rest (AES-256-GCM) & in transit (TLS 1.3)",
        "report_status": "pending",
        "report_generated_at": None,
        "external_ai_file_refs": [],
        "deletion_attempts": 0,
    }


def serialize_document(doc: Dict[str, Any]) -> Dict[str, Any]:
    """Strip internal fields (gridfs_file_id, _id, user_id internals) for API output."""
    def _iso(val: Any) -> Optional[str]:
        if isinstance(val, datetime):
            if val.tzinfo is None:
                val = val.replace(tzinfo=timezone.utc)
            return val.isoformat()
        return str(val) if val is not None else None

    return {
        "document_id": doc["document_id"],
        "filename": doc["filename"],
        "document_type": doc.get("document_type", "Contract / Agreement"),
        "file_size": doc.get("file_size", 0),
        "mime_type": doc.get("mime_type", "application/octet-stream"),
        "pages": doc.get("pages"),
        "is_scanned": bool(doc.get("is_scanned", False)),
        "ocr_used": bool(doc.get("ocr_used", False)),
        "preferred_language": doc.get("preferred_language", "en"),
        "upload_date": _iso(doc.get("upload_date")),
        "uploaded_at": _iso(doc.get("uploaded_at") or doc.get("upload_date")),
        "expires_at": _iso(doc.get("expires_at")),
        "status": doc.get("status", "uploaded"),
        "processing_status": doc.get("processing_status", doc.get("status", "uploaded")),
        "encryption_status": doc.get(
            "encryption_status",
            "Encrypted at rest (AES-256-GCM) & in transit (TLS 1.3)",
        ),
        "report_status": doc.get("report_status", "pending"),
        "report_generated_at": _iso(doc.get("report_generated_at")),
    }


def build_deletion_log(
    *,
    document_id: str,
    user_id: Optional[str],
    reason: str,
    status: str,
    attempts: int,
    max_attempts: int,
    step_results: Dict[str, Any],
    next_retry_at: Optional[datetime] = None,
    error_summary: Optional[List[str]] = None,
) -> Dict[str, Any]:
    """Build a deletion audit record containing NO sensitive contract text."""
    now = utc_now()
    return {
        "log_id": generate_log_id(),
        "document_id": document_id,
        "user_id": user_id,
        "reason": reason,
        "status": status,
        "attempts": attempts,
        "max_attempts": max_attempts,
        "step_results": step_results,
        "error_summary": error_summary or [],
        "next_retry_at": next_retry_at,
        "deleted_at": now if status == "completed" else None,
        "updated_at": now,
        "created_at": now,
    }
