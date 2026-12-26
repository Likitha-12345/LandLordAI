"""Pydantic schemas for multimodal voice assistant and universal multi-document RAG."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class SourceCitation(BaseModel):
    """Structured citation for a retrieved document chunk across any supported format."""

    model_config = ConfigDict(extra="ignore")

    document_id: str
    filename: str = ""
    file_type: str = "pdf"
    page_number: Optional[int] = Field(default=None, ge=1)
    sheet_name: Optional[str] = None
    row_range: Optional[str] = None
    slide_number: Optional[int] = Field(default=None, ge=1)
    section: str = ""
    chunk_index: int = 0
    excerpt: str = ""
    relevance: Optional[float] = None

    @property
    def location_label(self) -> str:
        """Human-readable source location tailored to the file format."""
        parts: List[str] = []
        if self.filename:
            parts.append(self.filename)
        if self.sheet_name:
            loc = f"Sheet '{self.sheet_name}'"
            if self.row_range:
                loc += f" (rows {self.row_range})"
            parts.append(loc)
        elif self.slide_number:
            parts.append(f"Slide {self.slide_number}")
        elif self.page_number:
            parts.append(f"Page {self.page_number}")
        if self.section:
            parts.append(self.section)
        return " - ".join(parts) if parts else self.document_id


class MultiDocumentChatRequest(BaseModel):
    """Question asked across one or more selected owned documents."""

    model_config = ConfigDict(extra="ignore")

    document_ids: List[str] = Field(..., min_length=1, max_length=20)
    question: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", min_length=2, max_length=16)
    conversation_id: Optional[str] = Field(default=None, max_length=64)

    @field_validator("question")
    @classmethod
    def clean_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned

    @field_validator("document_ids")
    @classmethod
    def dedupe_ids(cls, value: List[str]) -> List[str]:
        seen = set()
        out: List[str] = []
        for item in value:
            clean = str(item or "").strip()
            if clean and clean not in seen:
                seen.add(clean)
                out.append(clean)
        if not out:
            raise ValueError("At least one valid document_id is required.")
        return out


class MultiDocumentChatResponse(BaseModel):
    """Grounded answer with citations across selected documents."""

    conversation_id: str
    document_ids: List[str]
    question: str
    answer: str
    source: str = ""
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    rag_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    retrieval_mode: str = "Universal Multi-Document RAG (ChromaDB + GPT-OSS 120B)"
    not_found_in_document: bool = False
    language: str = "en"
    provider: str = "landlordai_groq_rag"
    created_at: str


class ChatUploadedDocumentItem(BaseModel):
    """Status entry for a single file uploaded directly into the RAG chatbot."""

    document_id: Optional[str] = None
    filename: str
    file_type: str = ""
    file_size: int = 0
    status: str  # ready | failed
    indexed_chunks: int = 0
    pages: Optional[int] = None
    ocr_used: bool = False
    error: Optional[str] = None
    expires_at: Optional[str] = None


class ChatUploadResponse(BaseModel):
    """Batch response returned by POST /api/chat/upload."""

    uploaded_count: int
    failed_count: int
    documents: List[ChatUploadedDocumentItem] = Field(default_factory=list)


class ChatDocumentSummary(BaseModel):
    """Document metadata entry displayed in the chatbot document selector."""

    document_id: str
    filename: str
    document_type: str = "Document"
    file_type: str = "pdf"
    file_size: int = 0
    mime_type: str = ""
    pages: Optional[int] = None
    ocr_used: bool = False
    status: str = "uploaded"
    indexed_chunks: int = 0
    upload_date: Optional[str] = None
    expires_at: Optional[str] = None


class TranscriptionResponse(BaseModel):
    """Response returned by POST /api/speech/transcribe and POST /api/voice/transcribe."""

    success: bool = True
    text: str
    language: str = "en"
    detected_language: Optional[str] = None
    model: str
    provider: str = "groq"


class SpeechRequest(BaseModel):
    """Request payload for POST /api/voice/speak."""

    model_config = ConfigDict(extra="ignore")

    text: str = Field(..., min_length=1, max_length=4000)
    language: str = Field(default="en", min_length=2, max_length=16)
    voice: Optional[str] = Field(default=None, max_length=64)

    @field_validator("text")
    @classmethod
    def clean_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Text to speak cannot be empty.")
        return cleaned


class SpeechFallbackResponse(BaseModel):
    """Returned when server TTS cannot serve the request and browser SpeechSynthesis should run."""

    fallback_to_browser: bool = True
    provider: str = "browser_speech_synthesis"
    language: str = "en"
    reason: str
    text: str


class VoiceConversationResponse(BaseModel):
    """End-to-end voice-to-voice pipeline response."""

    conversation_id: str
    document_ids: List[str]
    transcript: str
    detected_language: Optional[str] = None
    stt_model: str
    answer: str
    source: str = ""
    citations: List[Dict[str, Any]] = Field(default_factory=list)
    rag_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    not_found_in_document: bool = False
    language: str = "en"
    tts_provider: str
    audio_base64: Optional[str] = None
    audio_mime_type: Optional[str] = None
    fallback_to_browser: bool = False
    tts_fallback_reason: Optional[str] = None
    created_at: str
