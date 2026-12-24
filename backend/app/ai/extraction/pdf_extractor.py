"""PDF text extraction using PyMuPDF with scanned-page detection and OCR fallback."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from app.ai.extraction.ocr import (
    OCRExtractionError,
    is_tesseract_available,
    ocr_pdf_page,
)
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

logger = logging.getLogger(__name__)

# Pages with fewer non-whitespace characters than this threshold are treated as scanned.
SCANNED_PAGE_CHAR_THRESHOLD = 30


class DocumentExtractionError(RuntimeError):
    """Raised when a document cannot be parsed or yields no extractable text."""


def is_scanned_page_text(text: str, threshold: int = SCANNED_PAGE_CHAR_THRESHOLD) -> bool:
    """Return True if a page has too little embedded text and likely needs OCR."""
    compact = "".join((text or "").split())
    return len(compact) < threshold


def extract_pdf(
    file_bytes: bytes,
    *,
    ocr_enabled: bool = False,
    auto_ocr: bool = True,
    ocr_lang: str = "eng",
    ocr_dpi: int = 250,
    min_chars_per_page: int = SCANNED_PAGE_CHAR_THRESHOLD,
) -> ExtractedDocument:
    """Extract page-wise text from a PDF file using PyMuPDF and optional OCR fallback.

    Args:
        file_bytes: Raw decrypted PDF bytes.
        ocr_enabled: If True, explicitly run OCR on scanned pages (and raise if OCR fails
            and the page remains empty).
        auto_ocr: If True and Tesseract is installed, automatically OCR scanned pages.
        ocr_lang: Tesseract language code (default: "eng").
        ocr_dpi: Rasterization DPI used for OCR rendering.
        min_chars_per_page: Threshold below which a page is considered scanned.
    """
    if not file_bytes:
        raise DocumentExtractionError("PDF file is empty.")

    try:
        import fitz  # PyMuPDF
    except ImportError as exc:
        raise DocumentExtractionError(
            "PyMuPDF (fitz) is not installed. Install it with: pip install PyMuPDF"
        ) from exc

    try:
        pdf_doc = fitz.open(stream=file_bytes, filetype="pdf")
    except Exception as exc:
        logger.warning("Failed to open PDF stream (%s).", type(exc).__name__)
        raise DocumentExtractionError("Unable to open PDF file. The file may be corrupted.") from exc

    try:
        if pdf_doc.is_encrypted:
            raise DocumentExtractionError(
                "PDF file is password-protected or encrypted. Please upload an unlocked PDF."
            )

        total_pages = len(pdf_doc)
        if total_pages == 0:
            raise DocumentExtractionError("PDF file contains no pages.")

        pages: List[PageContent] = []
        warnings: List[str] = []
        any_ocr_used = False
        tesseract_ready: bool | None = None
        ocr_failures: List[str] = []

        for idx in range(total_pages):
            page_num = idx + 1
            page = pdf_doc.load_page(idx)
            raw_text = (page.get_text("text") or "").strip()
            page_ocr_used = False

            needs_ocr = is_scanned_page_text(raw_text, threshold=min_chars_per_page)
            should_try_ocr = needs_ocr and (ocr_enabled or auto_ocr)

            if should_try_ocr:
                if tesseract_ready is None:
                    tesseract_ready = is_tesseract_available()

                if ocr_enabled or tesseract_ready:
                    try:
                        ocr_text = ocr_pdf_page(
                            page,
                            dpi=ocr_dpi,
                            lang=ocr_lang,
                            page_number=page_num,
                        )
                        if ocr_text and len("".join(ocr_text.split())) > len("".join(raw_text.split())):
                            raw_text = ocr_text
                            page_ocr_used = True
                            any_ocr_used = True
                    except OCRExtractionError as exc:
                        ocr_failures.append(f"Page {page_num}: {exc}")
                        warnings.append(f"OCR failed on page {page_num}: {exc}")
                else:
                    warnings.append(
                        f"Page {page_num} appears scanned (minimal embedded text), "
                        "and Tesseract OCR is not available on this server."
                    )

            pages.append(PageContent(page=page_num, text=raw_text, ocr_used=page_ocr_used))

        has_any_text = any(bool((p.text or "").strip()) for p in pages)
        if not has_any_text:
            if ocr_failures:
                raise DocumentExtractionError(
                    "No text could be extracted from the PDF and OCR failed: "
                    + "; ".join(ocr_failures[:3])
                )
            if warnings:
                raise DocumentExtractionError(
                    "PDF appears to be scanned (no embedded text found). "
                    "Install Tesseract OCR or upload a searchable PDF."
                )
            raise DocumentExtractionError("PDF contains no extractable text.")

        method = "pymupdf+ocr" if any_ocr_used else "pymupdf"
        return ExtractedDocument(
            pages=pages,
            total_pages=total_pages,
            ocr_used=any_ocr_used,
            extraction_method=method,
            warnings=warnings,
        )
    finally:
        pdf_doc.close()


def extract_pdf_pages(
    file_bytes: bytes,
    *,
    ocr_enabled: bool = False,
    auto_ocr: bool = True,
    ocr_lang: str = "eng",
) -> Dict[str, Any]:
    """Convenience wrapper returning the common page-wise dictionary format."""
    extracted = extract_pdf(
        file_bytes,
        ocr_enabled=ocr_enabled,
        auto_ocr=auto_ocr,
        ocr_lang=ocr_lang,
    )
    return {
        "pages": [{"page": p.page, "text": p.text} for p in extracted.pages],
        "total_pages": extracted.total_pages,
        "ocr_used": extracted.ocr_used,
        "extraction_method": extracted.extraction_method,
        "warnings": extracted.warnings,
    }
