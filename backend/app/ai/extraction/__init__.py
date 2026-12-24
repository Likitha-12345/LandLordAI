"""Document extraction helpers for PDF, DOCX, and scanned pages (OCR)."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.ai.extraction.docx_extractor import extract_docx, extract_docx_pages
from app.ai.extraction.ocr import (
    OCRExtractionError,
    is_tesseract_available,
    ocr_image_bytes,
    ocr_pdf_page,
)
from app.ai.extraction.pdf_extractor import (
    DocumentExtractionError,
    extract_pdf,
    extract_pdf_pages,
    is_scanned_page_text,
)
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"

_PAGE_MARKER_RE = re.compile(r"^---\s*Page\s+(\d+)\s*---\s*$", re.MULTILINE)


def extract_document(
    file_bytes: bytes,
    mime_type: str,
    *,
    filename: str = "",
    ocr_enabled: bool = False,
    auto_ocr: bool = True,
) -> ExtractedDocument:
    """Dispatch document bytes to the appropriate PDF or DOCX extractor."""
    normalized_mime = (mime_type or "").split(";")[0].strip().lower()
    lower_name = (filename or "").lower()

    if normalized_mime in (PDF_MIME, "application/x-pdf") or lower_name.endswith(".pdf"):
        return extract_pdf(file_bytes, ocr_enabled=ocr_enabled, auto_ocr=auto_ocr)

    if (
        normalized_mime in (DOCX_MIME, "application/zip", "application/x-zip-compressed")
        or lower_name.endswith(".docx")
    ):
        return extract_docx(file_bytes)

    raise DocumentExtractionError(
        f"Unsupported document format '{mime_type or filename}'. Only PDF and DOCX are supported."
    )


def split_marked_text_to_pages(text: str) -> List[Dict[str, Any]]:
    """Recover page-wise dicts from combined text containing '--- Page N ---' markers."""
    cleaned = (text or "").strip()
    if not cleaned:
        return []

    matches = list(_PAGE_MARKER_RE.finditer(cleaned))
    if not matches:
        return [{"page": 1, "text": cleaned}]

    pages: List[Dict[str, Any]] = []
    for idx, match in enumerate(matches):
        page_num = int(match.group(1))
        start = match.end()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(cleaned)
        body = cleaned[start:end].strip()
        if body:
            pages.append({"page": page_num, "text": body})
    return pages or [{"page": 1, "text": cleaned}]


def normalize_pages(pages: Any) -> List[PageContent]:
    """Normalize dict/PageContent/string inputs into validated PageContent objects."""
    if isinstance(pages, ExtractedDocument):
        return pages.pages
    if isinstance(pages, str):
        raw_list = split_marked_text_to_pages(pages)
    elif isinstance(pages, dict) and "pages" in pages:
        raw_list = pages["pages"]
    elif isinstance(pages, list):
        raw_list = pages
    else:
        return []

    result: List[PageContent] = []
    for idx, item in enumerate(raw_list, start=1):
        if isinstance(item, PageContent):
            if (item.text or "").strip():
                result.append(item)
        elif isinstance(item, dict):
            page_num = int(item.get("page") or idx)
            body = str(item.get("text") or "").strip()
            if body:
                result.append(PageContent(page=max(1, page_num), text=body))
        elif isinstance(item, str) and item.strip():
            result.append(PageContent(page=idx, text=item.strip()))
    return result


__all__ = [
    "DOCX_MIME",
    "DocumentExtractionError",
    "OCRExtractionError",
    "PDF_MIME",
    "extract_document",
    "extract_docx",
    "extract_docx_pages",
    "extract_pdf",
    "extract_pdf_pages",
    "is_scanned_page_text",
    "is_tesseract_available",
    "normalize_pages",
    "ocr_image_bytes",
    "ocr_pdf_page",
    "split_marked_text_to_pages",
]
