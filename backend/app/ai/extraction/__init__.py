"""Universal document extraction helpers for PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, and images."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Dict, List

from app.ai.extraction.docx_extractor import extract_docx, extract_docx_pages
from app.ai.extraction.image_ocr import extract_image_text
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
from app.ai.extraction.pptx_extractor import extract_pptx
from app.ai.extraction.spreadsheet_extractor import extract_spreadsheet
from app.ai.extraction.text_extractor import extract_text_file, extract_text_pages
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

PDF_MIME = "application/pdf"
DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
TXT_MIME = "text/plain"
MD_MIME = "text/markdown"
CSV_MIME = "text/csv"
XLSX_MIME = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
PPTX_MIME = "application/vnd.openxmlformats-officedocument.presentationml.presentation"
PNG_MIME = "image/png"
JPEG_MIME = "image/jpeg"

_PAGE_MARKER_RE = re.compile(r"^---\s*Page\s+(\d+)\s*---\s*$", re.MULTILINE)


def infer_file_type(mime_type: str = "", filename: str = "") -> str:
    """Resolve canonical short file_type string from extension or MIME type."""
    ext = Path(filename or "").suffix.lower().lstrip(".")
    if ext in ("pdf", "docx", "txt", "md", "markdown", "csv", "xlsx", "pptx", "png", "jpg", "jpeg"):
        if ext == "markdown":
            return "md"
        if ext == "jpeg":
            return "jpg"
        return ext

    mime = (mime_type or "").split(";")[0].strip().lower()
    mapping = {
        PDF_MIME: "pdf",
        "application/x-pdf": "pdf",
        DOCX_MIME: "docx",
        TXT_MIME: "txt",
        MD_MIME: "md",
        CSV_MIME: "csv",
        XLSX_MIME: "xlsx",
        PPTX_MIME: "pptx",
        PNG_MIME: "png",
        JPEG_MIME: "jpg",
    }
    return mapping.get(mime, "")


def extract_document(
    file_bytes: bytes,
    mime_type: str,
    *,
    filename: str = "",
    ocr_enabled: bool = False,
    auto_ocr: bool = True,
) -> ExtractedDocument:
    """Dispatch document bytes to the appropriate extractor (returns ExtractedDocument)."""
    result = extract_any_document(
        file_bytes=file_bytes,
        mime_type=mime_type,
        filename=filename,
        ocr_enabled=ocr_enabled,
        auto_ocr=auto_ocr,
    )
    return result["extracted"]


def extract_any_document(
    file_bytes: bytes,
    mime_type: str = "",
    *,
    filename: str = "",
    ocr_enabled: bool = False,
    auto_ocr: bool = True,
) -> Dict[str, Any]:
    """Extract text and rich format-specific citation blocks from any supported file."""
    file_type = infer_file_type(mime_type, filename)

    if file_type == "pdf":
        extracted = extract_pdf(file_bytes, ocr_enabled=ocr_enabled, auto_ocr=auto_ocr)
        units = [
            {
                "text": p.text,
                "page_number": p.page,
                "sheet_name": None,
                "row_range": None,
                "slide_number": None,
                "section": "",
            }
            for p in extracted.pages
            if (p.text or "").strip()
        ]
    elif file_type == "docx":
        extracted = extract_docx(file_bytes)
        units = [
            {
                "text": p.text,
                "page_number": p.page,
                "sheet_name": None,
                "row_range": None,
                "slide_number": None,
                "section": "",
            }
            for p in extracted.pages
            if (p.text or "").strip()
        ]
    elif file_type in ("txt", "md"):
        extracted = extract_text_file(file_bytes, file_type=file_type)
        units = [
            {
                "text": p.text,
                "page_number": p.page,
                "sheet_name": None,
                "row_range": None,
                "slide_number": None,
                "section": "",
            }
            for p in extracted.pages
            if (p.text or "").strip()
        ]
    elif file_type in ("csv", "xlsx"):
        sp = extract_spreadsheet(file_bytes, file_type=file_type)
        extracted = sp["extracted"]
        units = [
            {
                "text": blk["text"],
                "page_number": None,
                "sheet_name": blk["sheet_name"],
                "row_range": blk["row_range"],
                "slide_number": None,
                "section": f"Sheet {blk['sheet_name']}",
            }
            for blk in sp["blocks"]
        ]
    elif file_type == "pptx":
        pr = extract_pptx(file_bytes)
        extracted = pr["extracted"]
        units = [
            {
                "text": s["text"],
                "page_number": None,
                "sheet_name": None,
                "row_range": None,
                "slide_number": s["slide_number"],
                "section": s["section"],
            }
            for s in pr["slides"]
        ]
    elif file_type in ("png", "jpg"):
        extracted = extract_image_text(file_bytes)
        units = [
            {
                "text": p.text,
                "page_number": 1,
                "sheet_name": None,
                "row_range": None,
                "slide_number": None,
                "section": "OCR Image",
            }
            for p in extracted.pages
            if (p.text or "").strip()
        ]
    else:
        raise DocumentExtractionError(
            f"Unsupported document format '{mime_type or filename}'. "
            "Supported formats: PDF, DOCX, TXT, MD, CSV, XLSX, PPTX, PNG, JPG."
        )

    return {
        "file_type": file_type,
        "extracted": extracted,
        "units": units,
    }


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
    "CSV_MIME",
    "DOCX_MIME",
    "DocumentExtractionError",
    "JPEG_MIME",
    "MD_MIME",
    "OCRExtractionError",
    "PDF_MIME",
    "PNG_MIME",
    "PPTX_MIME",
    "TXT_MIME",
    "XLSX_MIME",
    "extract_any_document",
    "extract_document",
    "extract_docx",
    "extract_docx_pages",
    "extract_image_text",
    "extract_pdf",
    "extract_pdf_pages",
    "extract_pptx",
    "extract_spreadsheet",
    "extract_text_file",
    "extract_text_pages",
    "infer_file_type",
    "is_scanned_page_text",
    "is_tesseract_available",
    "normalize_pages",
    "ocr_image_bytes",
    "ocr_pdf_page",
    "split_marked_text_to_pages",
]
