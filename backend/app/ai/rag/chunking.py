"""Page-aware contract text chunking using LangChain text splitters."""

from __future__ import annotations

import re
from typing import List

from app.ai.schemas.analysis_schema import DocumentChunk, PageContent

DEFAULT_CHUNK_SIZE = 900
DEFAULT_CHUNK_OVERLAP = 150

_CLAUSE_HINT_RE = re.compile(
    r"^(?:#{1,3}\s+|(?:section|clause|article)\s+\d+(?:\.\d+)*[:.\s\-–—]+|\d+(?:\.\d+)+\s+)(.{3,80})$",
    re.IGNORECASE,
)


def detect_clause_hint(text: str, fallback: str = "") -> str:
    """Detect a clause or section heading from the start of a text chunk."""
    for line in (text or "").splitlines()[:4]:
        cleaned = line.strip()
        if not cleaned or len(cleaned) > 100:
            continue
        if _CLAUSE_HINT_RE.match(cleaned):
            return cleaned.lstrip("#").strip(" :-–—")
        if cleaned.isupper() and 4 <= len(cleaned) <= 60:
            return cleaned.title()
    return fallback


def _split_text_fallback(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    """Simple recursive paragraph/sentence splitter used if LangChain splitter is absent."""
    if len(text) <= chunk_size:
        return [text.strip()] if text.strip() else []

    step = max(1, chunk_size - min(chunk_overlap, chunk_size // 2))
    chunks: List[str] = []
    start = 0
    while start < len(text):
        end = min(len(text), start + chunk_size)
        if end < len(text):
            # Prefer breaking on paragraph, newline, or sentence boundary
            for sep in ("\n\n", "\n", ". ", " "):
                pos = text.rfind(sep, start + step // 2, end)
                if pos != -1:
                    end = pos + len(sep)
                    break
        piece = text[start:end].strip()
        if piece:
            chunks.append(piece)
        if end >= len(text):
            break
        start = max(start + 1, end - chunk_overlap)
    return chunks


def _split_single_page(text: str, chunk_size: int, chunk_overlap: int) -> List[str]:
    """Split a single page's text using LangChain RecursiveCharacterTextSplitter when available."""
    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=["\n\n", "\n", ". ", "; ", " ", ""],
            length_function=len,
        )
        return [c.strip() for c in splitter.split_text(text) if c.strip()]
    except ImportError:
        return _split_text_fallback(text, chunk_size, chunk_overlap)


def chunk_pages(
    pages: List[PageContent],
    *,
    document_id: str,
    user_id: str = "",
    chunk_size: int = DEFAULT_CHUNK_SIZE,
    chunk_overlap: int = DEFAULT_CHUNK_OVERLAP,
) -> List[DocumentChunk]:
    """Split extracted contract pages into overlapping chunks preserving page & doc metadata."""
    clean_doc_id = (document_id or "").strip()
    if not clean_doc_id:
        raise ValueError("document_id is required when chunking contract text.")

    clean_user_id = (user_id or "").strip()
    chunks: List[DocumentChunk] = []
    chunk_index = 0
    last_hint = ""

    for page in sorted(pages, key=lambda p: p.page):
        body = (page.text or "").strip()
        if not body:
            continue
        pieces = _split_single_page(body, chunk_size=chunk_size, chunk_overlap=chunk_overlap)
        for piece in pieces:
            hint = detect_clause_hint(piece, fallback=last_hint)
            if hint:
                last_hint = hint
            chunks.append(
                DocumentChunk(
                    chunk_id=f"{clean_doc_id}:p{page.page}:c{chunk_index}",
                    document_id=clean_doc_id,
                    user_id=clean_user_id,
                    page=page.page,
                    chunk_index=chunk_index,
                    text=piece,
                    clause_hint=hint,
                )
            )
            chunk_index += 1

    return chunks
