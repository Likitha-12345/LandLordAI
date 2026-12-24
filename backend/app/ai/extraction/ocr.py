"""Tesseract OCR helper for scanned PDF pages and document images."""

from __future__ import annotations

import io
import logging
import os
import shutil
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Common Windows install locations checked when Tesseract is not on PATH
_WINDOWS_TESSERACT_CANDIDATES = (
    r"C:\Program Files\Tesseract-OCR\tesseract.exe",
    r"C:\Program Files (x86)\Tesseract-OCR\tesseract.exe",
)


class OCRExtractionError(RuntimeError):
    """Raised when OCR cannot be completed due to missing dependencies or failures."""


def _find_tesseract_binary() -> Optional[str]:
    """Locate the Tesseract executable via env var, PATH, or default Windows paths."""
    configured = os.getenv("TESSERACT_CMD", "").strip()
    if configured and os.path.isfile(configured):
        return configured

    on_path = shutil.which("tesseract")
    if on_path:
        return on_path

    for candidate in _WINDOWS_TESSERACT_CANDIDATES:
        if os.path.isfile(candidate):
            return candidate

    return None


def is_tesseract_available() -> bool:
    """Return True if pytesseract, Pillow, and the Tesseract binary are usable."""
    try:
        import PIL  # noqa: F401
        import pytesseract  # noqa: F401
    except ImportError:
        return False
    return _find_tesseract_binary() is not None


def _configure_pytesseract() -> Any:
    """Import and configure pytesseract with the located Tesseract binary."""
    try:
        import pytesseract
    except ImportError as exc:
        raise OCRExtractionError(
            "pytesseract is not installed. Install it with: pip install pytesseract Pillow"
        ) from exc

    binary = _find_tesseract_binary()
    if not binary:
        raise OCRExtractionError(
            "Tesseract OCR executable was not found. Install Tesseract OCR and ensure "
            "it is on PATH or set the TESSERACT_CMD environment variable."
        )

    pytesseract.pytesseract.tesseract_cmd = binary
    return pytesseract


def ocr_image_bytes(
    image_bytes: bytes,
    *,
    lang: str = "eng",
    page_number: Optional[int] = None,
) -> str:
    """Run Tesseract OCR on encoded image bytes (PNG/JPEG/TIFF).

    Raises OCRExtractionError on missing dependencies, corrupt images, or empty failure.
    """
    if not image_bytes:
        raise OCRExtractionError("Cannot run OCR on empty image data.")

    try:
        from PIL import Image
    except ImportError as exc:
        raise OCRExtractionError(
            "Pillow is not installed. Install it with: pip install Pillow"
        ) from exc

    pytesseract = _configure_pytesseract()

    try:
        with Image.open(io.BytesIO(image_bytes)) as img:
            prepared = img.convert("L") if img.mode not in ("RGB", "L") else img
            text = pytesseract.image_to_string(prepared, lang=lang)
    except pytesseract.TesseractError as exc:
        logger.warning(
            "Tesseract OCR failed on page %s (%s).",
            page_number if page_number is not None else "unknown",
            type(exc).__name__,
        )
        raise OCRExtractionError(
            f"Tesseract OCR failed for page {page_number or 'unknown'}: {exc}"
        ) from exc
    except Exception as exc:
        logger.warning(
            "Image decoding or OCR failed on page %s (%s).",
            page_number if page_number is not None else "unknown",
            type(exc).__name__,
        )
        raise OCRExtractionError(
            f"Unable to process image for OCR on page {page_number or 'unknown'}."
        ) from exc

    return (text or "").strip()


def ocr_pdf_page(
    fitz_page: Any,
    *,
    dpi: int = 250,
    lang: str = "eng",
    page_number: int = 1,
) -> str:
    """Render a PyMuPDF page to PNG bytes and extract text using Tesseract OCR."""
    try:
        zoom = max(1.0, dpi / 72.0)
        import fitz

        matrix = fitz.Matrix(zoom, zoom)
        pixmap = fitz_page.get_pixmap(matrix=matrix, alpha=False)
        image_bytes = pixmap.tobytes("png")
    except Exception as exc:
        logger.warning("Failed to rasterize PDF page %d for OCR (%s).", page_number, type(exc).__name__)
        raise OCRExtractionError(f"Failed to render PDF page {page_number} for OCR.") from exc

    return ocr_image_bytes(image_bytes, lang=lang, page_number=page_number)
