"""Plain-text (.txt) and Markdown (.md) document extractor."""

from __future__ import annotations

import re
from typing import Any, Dict, List

from app.ai.extraction.pdf_extractor import DocumentExtractionError
from app.ai.schemas.analysis_schema import ExtractedDocument, PageContent

_MD_HEADING_RE = re.compile(r"^(#{1,3})\s+(.+)$", re.MULTILINE)


def _decode_text(file_bytes: bytes) -> str:
    """Decode UTF-8/UTF-8-SIG text safely with Latin-1 fallback."""
    if b"\x00" in file_bytes[:4096]:
        raise DocumentExtractionError("File appears to be binary rather than plain text.")
    for encoding in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            return file_bytes.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise DocumentExtractionError("Unable to decode text file encoding.")


def _split_markdown_sections(text: str) -> List[PageContent]:
    matches = list(_MD_HEADING_RE.finditer(text))
    if not matches:
        return [PageContent(page=1, text=text.strip(), ocr_used=False)]

    pages: List[PageContent] = []
    # Preamble before first heading
    preamble = text[: matches[0].start()].strip()
    if preamble:
        pages.append(PageContent(page=len(pages) + 1, text=preamble, ocr_used=False))

    for idx, match in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(text)
        section_text = text[match.start() : end].strip()
        if section_text:
            pages.append(PageContent(page=len(pages) + 1, text=section_text, ocr_used=False))
    return pages or [PageContent(page=1, text=text.strip(), ocr_used=False)]


def extract_text_file(file_bytes: bytes, *, file_type: str = "txt") -> ExtractedDocument:
    """Extract content from a TXT or Markdown document."""
    if not file_bytes:
        raise DocumentExtractionError("Uploaded text file is empty.")

    raw = _decode_text(file_bytes).replace("\r\n", "\n").strip()
    if not raw:
        raise DocumentExtractionError("Uploaded text file contains no readable text.")

    is_md = file_type.lower().lstrip(".") in ("md", "markdown")
    pages = _split_markdown_sections(raw) if is_md else [PageContent(page=1, text=raw, ocr_used=False)]

    return ExtractedDocument(
        pages=pages,
        total_pages=len(pages),
        ocr_used=False,
        extraction_method="markdown" if is_md else "plain_text",
        warnings=[],
    )


def extract_text_pages(file_bytes: bytes, *, file_type: str = "txt") -> Dict[str, Any]:
    """Convenience wrapper returning normalized dict format."""
    extracted = extract_text_file(file_bytes, file_type=file_type)
    return {
        "pages": [{"page": p.page, "text": p.text} for p in extracted.pages],
        "total_pages": extracted.total_pages,
        "ocr_used": False,
        "extraction_method": extracted.extraction_method,
        "warnings": extracted.warnings,
    }
