"""AI & RAG integration interface coordinated with Member 3.

Member 3 develops the real NLP, OCR, RAG, ChromaDB, and Groq LLM logic separately.
To plug in Member 3's implementation without modifying backend routes:

1. Subclass `AIProviderInterface` (or implement the same method signatures).
2. Either call `set_ai_provider(MyProvider())` at startup OR set the environment
   variable `AI_PROVIDER_CLASS=package.module:MyProvider`.
"""

from __future__ import annotations

import importlib
import io
import logging
import zipfile
from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional
from xml.etree import ElementTree as ET

from app.config import get_settings
from app.models.document_models import utc_now

logger = logging.getLogger(__name__)


def extract_basic_text(file_bytes: bytes, mime_type: str) -> Dict[str, Any]:
    """Lightweight fallback text extraction for PDF and DOCX files.

    Member 3 can replace or extend this with OCR and layout-aware parsing.
    """
    text_parts: List[str] = []
    pages: Optional[int] = None

    if mime_type == "application/pdf":
        try:
            from pypdf import PdfReader

            reader = PdfReader(io.BytesIO(file_bytes))
            pages = len(reader.pages)
            for page in reader.pages:
                text_parts.append((page.extract_text() or "").strip())
        except Exception:
            logger.warning("Fallback PDF text extraction could not parse document.")
    elif mime_type == "application/vnd.openxmlformats-officedocument.wordprocessingml.document":
        try:
            with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
                if "word/document.xml" in zf.namelist():
                    xml_data = zf.read("word/document.xml")
                    root = ET.fromstring(xml_data)
                    paragraphs = []
                    for elem in root.iter():
                        if elem.tag.endswith("}t") and elem.text:
                            paragraphs.append(elem.text)
                    text_parts.append(" ".join(paragraphs))
        except Exception:
            logger.warning("Fallback DOCX text extraction could not parse document.")

    combined = "\n\n".join(part for part in text_parts if part).strip()
    return {
        "text": combined,
        "pages": pages,
        "ocr_used": False,
    }


class AIProviderInterface(ABC):
    """Contract between Member 2 (backend) and Member 3 (AI/RAG/ChromaDB)."""

    provider_name: str = "custom"

    @abstractmethod
    def extract_text(
        self,
        *,
        document_id: str,
        file_bytes: bytes,
        mime_type: str,
        filename: str,
        ocr_enabled: bool = False,
    ) -> Dict[str, Any]:
        """Extract text from a decrypted PDF/DOCX contract."""

    @abstractmethod
    def analyze_contract(
        self,
        *,
        document_id: str,
        text: str,
        filename: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Return structured contract analysis matching docs/API_CONTRACT.md."""

    @abstractmethod
    def chat_with_contract(
        self,
        *,
        document_id: str,
        question: str,
        language: str = "en",
        analysis: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Answer a user question grounded in retrieved contract chunks."""

    @abstractmethod
    def compare_contracts(
        self,
        *,
        file1_bytes: bytes,
        file1_name: str,
        file1_mime: str,
        file2_bytes: bytes,
        file2_name: str,
        file2_mime: str,
    ) -> Dict[str, Any]:
        """Compare two contract files and return structured differences."""

    @abstractmethod
    def delete_vector_embeddings(self, document_id: str) -> Dict[str, Any]:
        """Delete all ChromaDB chunks and embeddings associated with `document_id`."""

    @abstractmethod
    def delete_third_party_files(
        self,
        document_id: str,
        external_file_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Request deletion of any third-party AI provider stored files (e.g., Groq)."""


class DefaultStubAIProvider(AIProviderInterface):
    """Safe integration stub used until Member 3 connects the live AI/RAG pipeline."""

    provider_name = "integration_stub"

    def extract_text(
        self,
        *,
        document_id: str,
        file_bytes: bytes,
        mime_type: str,
        filename: str,
        ocr_enabled: bool = False,
    ) -> Dict[str, Any]:
        extracted = extract_basic_text(file_bytes, mime_type)
        extracted["ocr_used"] = bool(ocr_enabled and not extracted["text"])
        return extracted

    def analyze_contract(
        self,
        *,
        document_id: str,
        text: str,
        filename: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        char_count = len(text)
        summary = (
            f"Text extraction completed ({char_count} characters) for '{filename}', "
            "but the live AI/RAG analyzer (Member 3) is not yet connected. "
            "Connect AI_PROVIDER_CLASS to populate full structured contract insights."
            if char_count > 0
            else (
                f"Document '{filename}' was received, but no extractable text was found "
                "and the live AI/OCR analyzer (Member 3) is not yet connected."
            )
        )
        return {
            "summary": summary,
            "parties": [],
            "important_dates": [],
            "obligations": [],
            "payment_terms": [],
            "clauses": [],
            "confidentiality_conditions": [],
            "termination_conditions": [],
            "potential_risks": [],
            "source_references": [],
            "sections": [],
            "glossary": [],
            "checklist": [],
            "external_ai_file_refs": [],
            "provider": self.provider_name,
        }

    def chat_with_contract(
        self,
        *,
        document_id: str,
        question: str,
        language: str = "en",
        analysis: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        return {
            "answer": (
                "The live RAG chatbot service (Member 3) is not yet connected. "
                "Your question has been validated against your owned document."
            ),
            "source": "AI Integration Stub",
            "rag_chunks": [],
            "retrieval_mode": "Integration Stub (Member 3 pending)",
            "language": language,
            "provider": self.provider_name,
        }

    def compare_contracts(
        self,
        *,
        file1_bytes: bytes,
        file1_name: str,
        file1_mime: str,
        file2_bytes: bytes,
        file2_name: str,
        file2_mime: str,
    ) -> Dict[str, Any]:
        text1 = extract_basic_text(file1_bytes, file1_mime)["text"]
        text2 = extract_basic_text(file2_bytes, file2_mime)["text"]
        identical = bool(text1 and text2 and text1 == text2)
        return {
            "original_filename": file1_name,
            "revised_filename": file2_name,
            "compared_at": utc_now().isoformat(),
            "provider": self.provider_name,
            "summary": {
                "total_changes": 0,
                "added": 0,
                "deleted": 0,
                "modified": 0,
                "overview": (
                    "Extracted text of both documents appears identical."
                    if identical
                    else "Live semantic contract comparison (Member 3) is not yet connected."
                ),
            },
            "changes": [],
        }

    def delete_vector_embeddings(self, document_id: str) -> Dict[str, Any]:
        logger.debug("ChromaDB deletion hook invoked for %s (stub mode).", document_id)
        return {
            "ok": True,
            "status": "skipped_not_configured",
            "detail": "ChromaDB adapter not configured yet (Member 3 integration hook).",
        }

    def delete_third_party_files(
        self,
        document_id: str,
        external_file_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if not external_file_refs:
            return {
                "ok": True,
                "status": "no_external_files",
                "detail": "No third-party AI file references recorded for this document.",
            }
        return {
            "ok": False,
            "status": "adapter_required",
            "detail": "External AI file refs exist, but no provider deletion adapter is configured.",
        }


_provider_instance: Optional[AIProviderInterface] = None


def set_ai_provider(provider: Optional[AIProviderInterface]) -> None:
    """Register Member 3's AI provider (or reset to None for default/tests)."""
    global _provider_instance
    _provider_instance = provider


def _load_provider_from_env() -> AIProviderInterface:
    class_path = get_settings().ai_provider_class.strip()
    if not class_path:
        return DefaultStubAIProvider()

    module_name, sep, attr_name = class_path.partition(":")
    if not sep or not module_name or not attr_name:
        logger.error("Invalid AI_PROVIDER_CLASS format; expected 'module.path:ClassName'.")
        return DefaultStubAIProvider()

    try:
        module = importlib.import_module(module_name)
        cls = getattr(module, attr_name)
        instance = cls()
        if not isinstance(instance, AIProviderInterface):
            logger.error("Configured AI_PROVIDER_CLASS does not inherit AIProviderInterface.")
            return DefaultStubAIProvider()
        logger.info("Loaded AI provider '%s'.", class_path)
        return instance
    except Exception:
        logger.exception("Failed to load AI_PROVIDER_CLASS '%s'; falling back to stub.", class_path)
        return DefaultStubAIProvider()


def get_ai_provider() -> AIProviderInterface:
    """Return the active AI/RAG provider instance."""
    global _provider_instance
    if _provider_instance is None:
        _provider_instance = _load_provider_from_env()
    return _provider_instance
