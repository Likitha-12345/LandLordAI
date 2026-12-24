"""DOCX extraction using python-docx preserving paragraphs, tables, and logical pages."""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List

from app.ai.extraction.pdf_extractor import DocumentExtractionError
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

logger = logging.getLogger(__name__)

_WORD_NS = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
_P_TAG = f"{_WORD_NS}p"
_TBL_TAG = f"{_WORD_NS}tbl"
_BR_TAG = f"{_WORD_NS}br"
_TYPE_ATTR = f"{_WORD_NS}type"
_LAST_RENDERED_BREAK = f"{_WORD_NS}lastRenderedPageBreak"


def _paragraph_has_page_break(paragraph_element: Any) -> bool:
    """Detect explicit or rendered page breaks inside a DOCX paragraph element."""
    for elem in paragraph_element.iter():
        if elem.tag == _LAST_RENDERED_BREAK:
            return True
        if elem.tag == _BR_TAG and elem.attrib.get(_TYPE_ATTR) == "page":
            return True
    return False


def _format_table(table: Any) -> str:
    """Format a python-docx Table as clean pipe-separated rows."""
    rows_out: List[str] = []
    for row in table.rows:
        cells = [" ".join((cell.text or "").split()) for cell in row.cells]
        if any(cells):
            rows_out.append(" | ".join(cells))
    return "\n".join(rows_out)


def extract_docx(file_bytes: bytes) -> ExtractedDocument:
    """Extract structured paragraphs and tables from a DOCX file.

    Preserves reading order of paragraphs and tables, detects headings for context,
    and splits pages on explicit Word page breaks when present.
    """
    if not file_bytes:
        raise DocumentExtractionError("DOCX file is empty.")

    try:
        from docx import Document
        from docx.table import Table
        from docx.text.paragraph import Paragraph
    except ImportError as exc:
        raise DocumentExtractionError(
            "python-docx is not installed. Install it with: pip install python-docx"
        ) from exc

    try:
        doc = Document(io.BytesIO(file_bytes))
    except Exception as exc:
        logger.warning("Failed to open DOCX stream (%s).", type(exc).__name__)
        raise DocumentExtractionError(
            "Unable to open DOCX file. The file may be corrupted or unsupported."
        ) from exc

    page_buffers: List[List[str]] = [[]]

    # Include header text once on page 1 if meaningful
    header_lines: List[str] = []
    for section in doc.sections[:1]:
        header = section.header
        if header:
            for p in header.paragraphs:
                txt = (p.text or "").strip()
                if txt and txt not in header_lines:
                    header_lines.append(txt)
    if header_lines:
        page_buffers[0].append("[Header] " + " | ".join(header_lines))

    # Walk document body elements in exact reading order (paragraphs & tables interleaved)
    body = doc.element.body
    for child in body.iterchildren():
        if child.tag == _P_TAG:
            paragraph = Paragraph(child, doc)
            text = (paragraph.text or "").strip()
            has_break = _paragraph_has_page_break(child)

            if text:
                style_name = (paragraph.style.name if paragraph.style else "") or ""
                if style_name.lower().startswith("heading"):
                    page_buffers[-1].append(f"## {text}")
                else:
                    page_buffers[-1].append(text)

            if has_break and any(page_buffers[-1]):
                page_buffers.append([])
        elif child.tag == _TBL_TAG:
            table = Table(child, doc)
            formatted = _format_table(table)
            if formatted:
                page_buffers[-1].append("[Table]\n" + formatted)

    pages: List[PageContent] = []
    page_num = 1
    for buf in page_buffers:
        joined = "\n\n".join(line for line in buf if line.strip()).strip()
        if joined:
            pages.append(PageContent(page=page_num, text=joined, ocr_used=False))
            page_num += 1

    if not pages:
        raise DocumentExtractionError("DOCX file contains no extractable text or tables.")

    return ExtractedDocument(
        pages=pages,
        total_pages=len(pages),
        ocr_used=False,
        extraction_method="python-docx",
        warnings=[],
    )


def extract_docx_pages(file_bytes: bytes) -> Dict[str, Any]:
    """Convenience wrapper returning the common page-wise dictionary format."""
    extracted = extract_docx(file_bytes)
    return {
        "pages": [{"page": p.page, "text": p.text} for p in extracted.pages],
        "total_pages": extracted.total_pages,
        "ocr_used": False,
        "extraction_method": extracted.extraction_method,
        "warnings": extracted.warnings,
    }
