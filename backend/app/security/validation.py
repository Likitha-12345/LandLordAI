"""Input sanitization and strict file validation (size, extension, signature)."""

from __future__ import annotations

import io
import os
import re
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Tuple

from fastapi import HTTPException, status

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

ALLOWED_EXTENSIONS = {
    ".pdf": PDF_MIME,
    ".docx": DOCX_MIME,
}

ALLOWED_MIME_TYPES = {
    ".pdf": {PDF_MIME, "application/x-pdf", "application/octet-stream"},
    ".docx": {
        DOCX_MIME,
        "application/zip",
        "application/x-zip-compressed",
        "application/octet-stream",
    },
}

DOC_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{4,64}$")
SAFE_FILENAME_CHARS = re.compile(r"[^A-Za-z0-9._\- ]+")


@dataclass(frozen=True)
class ValidatedFile:
    filename: str
    extension: str
    mime_type: str
    size_bytes: int
    content: bytes


def validate_document_id(document_id: str) -> str:
    """Validate document_id format to prevent injection or malformed lookups."""
    cleaned = document_id.strip()
    if not DOC_ID_PATTERN.match(cleaned):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid document identifier format.",
        )
    return cleaned


def sanitize_filename(raw_name: str | None) -> str:
    """Strip directory traversal, null bytes, and unsafe characters from filenames."""
    if not raw_name:
        return "document"
    cleaned = raw_name.replace("\x00", "").strip()
    base = os.path.basename(cleaned.replace("\\", "/"))
    base = SAFE_FILENAME_CHARS.sub("_", base).strip(" .")
    if not base:
        return "document"
    if len(base) > 180:
        stem, ext = os.path.splitext(base)
        base = f"{stem[: 180 - len(ext)]}{ext}"
    return base


def _check_pdf_signature(content: bytes) -> bool:
    """Verify PDF magic header (%PDF-)."""
    return content.lstrip()[:5] == b"%PDF-" or content[:5] == b"%PDF-"


def _check_docx_signature(content: bytes) -> Tuple[bool, str]:
    """Verify DOCX is a valid ZIP archive containing required OOXML markers."""
    if len(content) < 4 or content[:4] not in (b"PK\x03\x04", b"PK\x05\x06", b"PK\x07\x08"):
        return False, "File signature does not match a valid DOCX archive."

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            names = set(zf.namelist())
            if "[Content_Types].xml" not in names or "word/document.xml" not in names:
                return False, "ZIP archive does not appear to be a valid DOCX document."
            # Guard against extreme zip-bomb expansion ratios
            total_uncompressed = sum(info.file_size for info in zf.infolist())
            if total_uncompressed > 100 * 1024 * 1024:
                return False, "DOCX uncompressed content exceeds safety limit."
            if len(content) > 0 and total_uncompressed / len(content) > 200:
                return False, "DOCX archive compression ratio exceeds safety limit."
    except (zipfile.BadZipFile, ValueError):
        return False, "File is not a valid DOCX archive."

    return True, ""


def validate_uploaded_file(
    *,
    raw_filename: str | None,
    content_type: str | None,
    content: bytes,
    max_size_bytes: int,
) -> ValidatedFile:
    """Validate uploaded file name, extension, MIME type, size, and binary signature."""
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )

    if len(content) > max_size_bytes:
        max_mb = max_size_bytes / (1024 * 1024)
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"File exceeds maximum allowed size of {max_mb:.0f} MB.",
        )

    safe_name = sanitize_filename(raw_filename)
    ext = Path(safe_name).suffix.lower()

    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file format. Only PDF and DOCX files are allowed.",
        )

    if content_type:
        normalized_mime = content_type.split(";")[0].strip().lower()
        if normalized_mime not in ALLOWED_MIME_TYPES[ext]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"MIME type '{normalized_mime}' does not match '{ext}' file extension.",
            )

    if ext == ".pdf":
        if not _check_pdf_signature(content):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid PDF file signature.",
            )
    elif ext == ".docx":
        ok, error_msg = _check_docx_signature(content)
        if not ok:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=error_msg,
            )

    canonical_mime = ALLOWED_EXTENSIONS[ext]
    return ValidatedFile(
        filename=safe_name,
        extension=ext,
        mime_type=canonical_mime,
        size_bytes=len(content),
        content=content,
    )
