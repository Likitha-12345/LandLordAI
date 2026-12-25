"""PowerPoint (.pptx) extractor preserving slide numbers, titles, tables, and notes."""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List

from app.ai.extraction.pdf_extractor import DocumentExtractionError
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

logger = logging.getLogger(__name__)


def extract_pptx(file_bytes: bytes) -> Dict[str, Any]:
    """Extract slide-by-slide text, tables, and speaker notes from a PPTX presentation."""
    if not file_bytes:
        raise DocumentExtractionError("PowerPoint file is empty.")

    try:
        from pptx import Presentation
    except ImportError as exc:
        raise DocumentExtractionError(
            "python-pptx is not installed. Install it with: pip install python-pptx"
        ) from exc

    try:
        prs = Presentation(io.BytesIO(file_bytes))
    except Exception as exc:
        logger.warning("Failed to parse PPTX (%s).", type(exc).__name__)
        raise DocumentExtractionError("Unable to open PowerPoint (.pptx) file. It may be corrupted.") from exc

    slides_out: List[Dict[str, Any]] = []
    pages: List[PageContent] = []

    for idx, slide in enumerate(prs.slides, start=1):
        lines: List[str] = []
        slide_title = ""
        if slide.shapes.title and slide.shapes.title.text:
            slide_title = slide.shapes.title.text.strip()
            lines.append(f"## Slide {idx}: {slide_title}")
        else:
            lines.append(f"## Slide {idx}")

        for shape in slide.shapes:
            if shape == slide.shapes.title:
                continue
            if getattr(shape, "has_text_frame", False):
                txt = "\n".join(
                    p.text.strip() for p in shape.text_frame.paragraphs if (p.text or "").strip()
                )
                if txt:
                    lines.append(txt)
            if getattr(shape, "has_table", False):
                table_rows = []
                for row in shape.table.rows:
                    cells = [" ".join((cell.text or "").split()) for cell in row.cells]
                    if any(cells):
                        table_rows.append(" | ".join(cells))
                if table_rows:
                    lines.append("[Table]\n" + "\n".join(table_rows))

        if getattr(slide, "has_notes_slide", False):
            notes_text = (slide.notes_slide.notes_text_frame.text or "").strip()
            if notes_text:
                lines.append(f"[Speaker Notes] {notes_text}")

        body = "\n\n".join(lines).strip()
        if body and body != f"## Slide {idx}":
            slides_out.append(
                {
                    "slide_number": idx,
                    "section": slide_title or f"Slide {idx}",
                    "text": body,
                }
            )
            pages.append(PageContent(page=idx, text=body, ocr_used=False))

    if not pages:
        raise DocumentExtractionError("PowerPoint file contains no extractable text.")

    extracted = ExtractedDocument(
        pages=pages,
        total_pages=len(pages),
        ocr_used=False,
        extraction_method="python-pptx",
        warnings=[],
    )
    return {
        "extracted": extracted,
        "slides": slides_out,
    }
