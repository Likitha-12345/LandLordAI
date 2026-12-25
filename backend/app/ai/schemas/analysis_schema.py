"""Pydantic schemas for Member 3 AI extraction, analysis, RAG, comparison, and reports."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field

LEGAL_DISCLAIMER = (
    "Disclaimer: This AI-generated output is for informational understanding only. "
    "It does not constitute legal advice and does not claim that any contract or "
    "clause is legally valid or invalid. Consult a qualified legal professional "
    "for legal interpretation or advice."
)


class PageContent(BaseModel):
    """Extracted text for a single document page or logical section."""

    model_config = ConfigDict(extra="ignore")

    page: int = Field(..., ge=1, description="1-indexed page number")
    text: str = Field(default="", description="Extracted text content")
    ocr_used: bool = Field(default=False, description="Whether OCR was used for this page")


class ExtractedDocument(BaseModel):
    """Normalized extraction output shared by PDF, DOCX, and OCR extractors."""

    model_config = ConfigDict(extra="ignore")

    pages: List[PageContent] = Field(default_factory=list)
    total_pages: int = Field(default=0, ge=0)
    ocr_used: bool = Field(default=False)
    extraction_method: str = Field(default="unknown")
    warnings: List[str] = Field(default_factory=list)

    @property
    def combined_text(self) -> str:
        """Join all pages with clear page markers so downstream parsers preserve page refs."""
        parts: List[str] = []
        for item in self.pages:
            cleaned = (item.text or "").strip()
            if cleaned:
                parts.append(f"--- Page {item.page} ---\n{cleaned}")
        return "\n\n".join(parts).strip()

    def to_pages_dict(self) -> Dict[str, Any]:
        """Return the common page-wise dict format."""
        return {
            "pages": [{"page": p.page, "text": p.text} for p in self.pages],
        }


class ContractSummary(BaseModel):
    """Plain-English summary of an agreement."""

    model_config = ConfigDict(extra="ignore")

    short_summary: str = Field(default="")
    detailed_summary: str = Field(default="")
    contract_purpose: str = Field(default="")
    main_terms_and_conditions: List[str] = Field(default_factory=list)
    glossary: List[Dict[str, str]] = Field(default_factory=list)
    source_pages: List[int] = Field(default_factory=list)


class PartyInfo(BaseModel):
    """Party explicitly mentioned in a contract."""

    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=1)
    role: str = Field(default="Not specified")
    responsibilities: str = Field(default="Not specified in the contract")
    contact_details: Optional[str] = Field(
        default=None,
        description="Only populated when explicitly present in the contract text.",
    )
    source: str = Field(default="")
    page: Optional[int] = Field(default=None, ge=1)


class ImportantDate(BaseModel):
    """Important contractual date or deadline extracted verbatim/faithfully."""

    model_config = ConfigDict(extra="ignore")

    label: str = Field(..., min_length=1)
    date: str = Field(default="Not mentioned in the contract")
    detail: str = Field(default="")
    category: str = Field(default="other")
    source: str = Field(default="")
    page: Optional[int] = Field(default=None, ge=1)


class PaymentTerm(BaseModel):
    """Financial or payment obligation preserving original currency and amounts."""

    model_config = ConfigDict(extra="ignore")

    item: str = Field(..., min_length=1)
    amount: str = Field(default="Not specified")
    currency: str = Field(default="")
    frequency: str = Field(default="Not specified")
    due_date: str = Field(default="Not specified")
    penalty: str = Field(default="")
    additional_charges: str = Field(default="")
    refund_conditions: str = Field(default="")
    source: str = Field(default="")
    page: Optional[int] = Field(default=None, ge=1)


class ClauseInfo(BaseModel):
    """Identified contract clause with plain-English explanation."""

    model_config = ConfigDict(extra="ignore")

    category: str = Field(default="Other")
    title: str = Field(default="Untitled Clause")
    original_excerpt: str = Field(default="")
    explanation: str = Field(default="")
    source: str = Field(default="")
    page: Optional[int] = Field(default=None, ge=1)


class ObligationInfo(BaseModel):
    """Party obligation with deadline, condition, and non-compliance consequence."""

    model_config = ConfigDict(extra="ignore")

    party: str = Field(default="Not specified")
    obligation: str = Field(..., min_length=1)
    deadline: str = Field(default="Not specified")
    conditions: str = Field(default="")
    consequences: str = Field(default="")
    source: str = Field(default="")
    page: Optional[int] = Field(default=None, ge=1)


class RiskItem(BaseModel):
    """Neutral review flag describing a potential concern without legal-validity claims."""

    model_config = ConfigDict(extra="ignore")

    title: str = Field(default="Potential Concern")
    label: Literal["Needs Review", "Important", "Unclear", "Missing Information"] = Field(
        default="Needs Review"
    )
    description: str = Field(default="")
    why_it_matters: str = Field(default="")
    relevant_clause: str = Field(default="")
    page: Optional[int] = Field(default=None, ge=1)
    source: str = Field(default="")
    suggested_question: str = Field(default="")


class SourceReference(BaseModel):
    """Rich source page/section/clause citation supporting an extracted claim."""

    model_config = ConfigDict(extra="allow")

    document_id: str = Field(default="")
    document_name: str = Field(default="")
    source_type: str = Field(default="PDF")
    page: int = Field(..., ge=1)
    page_number: Optional[int] = Field(default=None, ge=1)
    section_title: str = Field(default="")
    clause_name: str = Field(default="")
    topic: str = Field(default="")
    clause: str = Field(default="")
    section: str = Field(default="")
    excerpt: str = Field(default="")
    note: str = Field(default="")
    relevance_score: Optional[float] = Field(default=None)
    chunk_id: str = Field(default="")


class ContractAnalysisResult(BaseModel):
    """Complete structured contract analysis compatible with backend AnalysisResponse."""

    model_config = ConfigDict(extra="allow")

    document_id: str
    filename: str = ""
    language: str = "en"
    provider: str = "groq"
    summary: str = ""
    summary_details: ContractSummary = Field(default_factory=ContractSummary)
    parties: List[PartyInfo] = Field(default_factory=list)
    important_dates: List[ImportantDate] = Field(default_factory=list)
    payment_terms: List[PaymentTerm] = Field(default_factory=list)
    clauses: List[ClauseInfo] = Field(default_factory=list)
    obligations: List[ObligationInfo] = Field(default_factory=list)
    confidentiality_conditions: List[Dict[str, Any]] = Field(default_factory=list)
    termination_conditions: List[Dict[str, Any]] = Field(default_factory=list)
    potential_risks: List[RiskItem] = Field(default_factory=list)
    source_references: List[SourceReference] = Field(default_factory=list)
    sections: List[Dict[str, Any]] = Field(default_factory=list)
    glossary: List[Dict[str, Any]] = Field(default_factory=list)
    checklist: List[Dict[str, Any]] = Field(default_factory=list)
    external_ai_file_refs: List[str] = Field(default_factory=list)
    disclaimer: str = LEGAL_DISCLAIMER

    def to_backend_dict(self) -> Dict[str, Any]:
        """Serialize to the dict format expected by app.ai_integration.routes."""
        data = self.model_dump()
        # Preserve frontend-friendly summary string while keeping detailed summary fields
        if not data.get("summary") and self.summary_details.short_summary:
            data["summary"] = self.summary_details.short_summary
        return data


class DocumentChunk(BaseModel):
    """Chunk of contract text ready for embedding and vector storage."""

    chunk_id: str
    document_id: str
    user_id: str = ""
    page: int = Field(..., ge=1)
    chunk_index: int = Field(..., ge=0)
    text: str = Field(..., min_length=1)
    clause_hint: str = Field(default="")


class RetrievedChunk(BaseModel):
    """Chunk returned from vector similarity search with citation metadata."""

    chunk_id: str
    document_id: str
    page: int = Field(..., ge=1)
    text: str
    clause_hint: str = Field(default="")
    score: Optional[float] = Field(default=None)


class RAGAnswer(BaseModel):
    """Grounded chatbot answer with source page and clause citations."""

    answer: str
    source: str = ""
    cited_pages: List[int] = Field(default_factory=list)
    clause_references: List[str] = Field(default_factory=list)
    rag_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    retrieval_mode: str = "RAG (ChromaDB + Sentence-Transformers + Groq)"
    language: str = "en"
    provider: str = "groq"
    not_found_in_document: bool = False
    disclaimer: str = LEGAL_DISCLAIMER


class ComparisonChange(BaseModel):
    """Single detected difference separating factual text diff from AI explanation."""

    model_config = ConfigDict(extra="allow")

    id: str
    type: Literal["added", "deleted", "modified", "unchanged"]
    change_type: Literal["ADDED", "DELETED", "MODIFIED", "UNCHANGED"] = Field(default="MODIFIED")
    category: str = Field(
        default="clause",
        description="e.g. clause, payment_amount, date, responsibility, condition",
    )
    clause: str = Field(default="")
    clause_name: str = Field(default="")
    original_page: Optional[int] = Field(default=None, ge=1)
    revised_page: Optional[int] = Field(default=None, ge=1)
    updated_page: Optional[int] = Field(default=None, ge=1)
    page_ref: str = Field(default="")
    original_text: str = Field(default="")
    revised_text: str = Field(default="")
    updated_text: str = Field(default="")
    diff_excerpt: str = Field(default="")
    original_tokens: List[Dict[str, str]] = Field(default_factory=list)
    updated_tokens: List[Dict[str, str]] = Field(default_factory=list)
    impact: str = Field(default="")
    ai_explanation: str = Field(
        default="",
        description="Plain-English AI explanation clearly separated from raw diff text.",
    )
    explanation: str = Field(
        default="",
        description="Alias kept for compatibility with existing frontend components.",
    )
    explanation_source: str = Field(default="ai_generated")


class ContractComparisonResult(BaseModel):
    """Structured result for comparing two contract versions."""

    original_filename: str
    revised_filename: str
    compared_at: str
    provider: str = "groq"
    summary: Dict[str, Any] = Field(default_factory=dict)
    changes: List[ComparisonChange] = Field(default_factory=list)
    disclaimer: str = LEGAL_DISCLAIMER
