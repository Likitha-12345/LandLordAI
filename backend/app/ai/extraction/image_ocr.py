"""Image (.png, .jpg, .jpeg) OCR extractor built on Tesseract OCR."""

from __future__ import annotations

import logging

from app.ai.extraction.ocr import OCRExtractionError, ocr_image_bytes
from app.ai.extraction.pdf_extractor import DocumentExtractionError
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

logger = logging.getLogger(__name__)


def extract_image_text(
    file_bytes: bytes,
    *,
    lang: str = "eng",
) -> ExtractedDocument:
    """Extract text from a PNG/JPEG image using Tesseract OCR."""
    if not file_bytes:
        raise DocumentExtractionError("Image file is empty.")

    try:
        text = ocr_image_bytes(file_bytes, lang=lang, page_number=1)
    except OCRExtractionError as exc:
        logger.warning("Image OCR extraction failed (%s).", type(exc).__name__)
        raise DocumentExtractionError(
            f"Unable to extract text from image via OCR: {exc}"
        ) from exc

    cleaned = (text or "").strip()
    if not cleaned:
        raise DocumentExtractionError(
            "No readable text could be detected in the uploaded image."
        )

    return ExtractedDocument(
        pages=[PageContent(page=1, text=cleaned, ocr_used=True)],
        total_pages=1,
        ocr_used=True,
        extraction_method="tesseract_ocr_image",
        warnings=[],
    )
