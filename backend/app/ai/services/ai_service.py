"""Unified AI & Document Intelligence service and Member 2 AIProviderInterface adapter.

To plug into Member 2's existing FastAPI backend without modifying routes, set:
    AI_PROVIDER_CLASS=app.ai.services.ai_service:LandLordAIProvider
or call `app.ai_integration.service.set_ai_provider(LandLordAIProvider())`.
"""

from __future__ import annotations

import io
import logging
from typing import Any, Dict, List, Optional, Union

from app.ai.analysis.llm_client import GroqLLMClient, coerce_page, format_pages_for_prompt
from app.ai.analysis.risks import _normalize_label
from app.ai.comparison.compare import compare_contract_pages
from app.ai.extraction import extract_document, normalize_pages
from app.ai.rag.chatbot import ContractRAGChatbot
from app.ai.rag.chunking import chunk_pages
from app.ai.rag.embeddings import EmbeddingError, EmbeddingProvider, SentenceTransformerEmbedder
from app.ai.rag.vectorstore import ChromaVectorStore, VectorStoreError, get_vectorstore
from app.ai.reports.generator import generate_analysis_report as _generate_pdf_report
from app.ai.schemas.analysis_schema import (
    LEGAL_DISCLAIMER,
    ClauseInfo,
    ContractAnalysisResult,
    ContractSummary,
    ImportantDate,
    ObligationInfo,
    PageContent,
    PartyInfo,
    PaymentTerm,
    RiskItem,
    SourceReference,
)
from app.ai_integration.service import AIProviderInterface

logger = logging.getLogger(__name__)

_CONSOLIDATED_ANALYSIS_PROMPT = (
    "Analyze the uploaded contract and extract structured information.\n"
    "STRICT RULES:\n"
    "- Base every item strictly on the contract text. Never invent missing dates, names, amounts, or contact details.\n"
    "- Preserve original legal/company names, dates, numbers, currency symbols/codes, clause numbers, and `original_excerpt` verbatim.\n"
    "- Set contact_details to null unless explicitly written in the contract.\n"
    "- Do NOT claim the contract is legally valid or invalid, and do NOT give legal advice.\n"
    '- For potential_risks.label use ONLY: "Needs Review", "Important", "Unclear", or "Missing Information".\n'
    "- CRITICAL LANGUAGE RULE: Generate EVERY explanatory field, heading, summary, glossary definition, "
    "party role/responsibility, date label/detail, payment item/frequency/penalty/refund condition, "
    "clause category/title/explanation, obligation, risk title/description/why_it_matters/suggested_question "
    "in the requested target language. Do NOT leave any generated explanation in another language.\n\n"
    "Return a single JSON object with keys:\n"
    "{\n"
    '  "summary_details": {\n'
    '    "short_summary": "2-3 concise sentences",\n'
    '    "detailed_summary": "Plain-English walkthrough of the agreement",\n'
    '    "contract_purpose": "Primary purpose",\n'
    '    "main_terms_and_conditions": ["key term 1", "key term 2"],\n'
    '    "glossary": [{"term": "Legal term", "plain_english": "Simple explanation"}],\n'
    '    "source_pages": [1]\n'
    "  },\n"
    '  "parties": [{"name": "", "role": "", "responsibilities": "", "contact_details": null, "page": 1, "source": "Page 1"}],\n'
    '  "important_dates": [{"label": "", "date": "", "detail": "", "category": "start|end|renewal|payment_due|notice_period|termination|other", "page": 1, "source": "Page 1"}],\n'
    '  "payment_terms": [{"item": "", "amount": "", "currency": "", "frequency": "", "due_date": "", "penalty": "", "additional_charges": "", "refund_conditions": "", "page": 1, "source": "Page 1"}],\n'
    '  "clauses": [{"category": "Termination|Confidentiality|Payment|Renewal|Liability|Dispute Resolution|Penalty|Other", "title": "", "original_excerpt": "", "explanation": "", "page": 1, "source": "Page 1"}],\n'
    '  "obligations": [{"party": "", "obligation": "", "deadline": "", "conditions": "", "consequences": "", "page": 1, "source": "Page 1"}],\n'
    '  "potential_risks": [{"title": "", "label": "Needs Review", "description": "", "why_it_matters": "", "relevant_clause": "", "page": 1, "source": "Page 1", "suggested_question": ""}]\n'
    "}"
)


def _parse_consolidated_payload(
    data: Dict[str, Any],
) -> tuple[
    ContractSummary,
    List[PartyInfo],
    List[ImportantDate],
    List[ClauseInfo],
    List[PaymentTerm],
    List[ObligationInfo],
    List[RiskItem],
]:
    sd = data.get("summary_details") if isinstance(data.get("summary_details"), dict) else data
    raw_glossary = sd.get("glossary") or data.get("glossary") or []
    glossary = [
        {
            "term": str(g.get("term", "")).strip(),
            "plain_english": str(g.get("plain_english") or g.get("explanation") or "").strip(),
        }
        for g in raw_glossary
        if isinstance(g, dict) and g.get("term")
    ]
    summary_details = ContractSummary(
        short_summary=str(sd.get("short_summary") or data.get("summary") or "").strip(),
        detailed_summary=str(sd.get("detailed_summary") or "").strip(),
        contract_purpose=str(sd.get("contract_purpose") or "").strip(),
        main_terms_and_conditions=[
            str(t).strip() for t in (sd.get("main_terms_and_conditions") or []) if str(t).strip()
        ],
        glossary=glossary,
        source_pages=sorted(
            {p for p in (coerce_page(x) for x in (sd.get("source_pages") or [])) if p is not None}
        ),
    )

    parties: List[PartyInfo] = []
    for item in data.get("parties") or []:
        if not isinstance(item, dict) or not str(item.get("name") or "").strip():
            continue
        page = coerce_page(item.get("page"))
        raw_contact = item.get("contact_details")
        contact = str(raw_contact).strip() if raw_contact not in (None, "", "null", "None") else None
        parties.append(
            PartyInfo(
                name=str(item["name"]).strip(),
                role=str(item.get("role") or "Not specified").strip(),
                responsibilities=str(item.get("responsibilities") or "Not specified in the contract").strip(),
                contact_details=contact,
                source=str(item.get("source") or (f"Page {page}" if page else "")).strip(),
                page=page,
            )
        )

    dates: List[ImportantDate] = []
    for item in data.get("important_dates") or []:
        if not isinstance(item, dict) or not str(item.get("label") or "").strip():
            continue
        page = coerce_page(item.get("page"))
        dates.append(
            ImportantDate(
                label=str(item["label"]).strip(),
                date=str(item.get("date") or "Not mentioned in the contract").strip(),
                detail=str(item.get("detail") or "").strip(),
                category=str(item.get("category") or "other").strip(),
                source=str(item.get("source") or (f"Page {page}" if page else "")).strip(),
                page=page,
            )
        )

    clauses: List[ClauseInfo] = []
    for item in data.get("clauses") or []:
        if not isinstance(item, dict):
            continue
        title = str(item.get("title") or item.get("category") or "").strip()
        if not title:
            continue
        page = coerce_page(item.get("page"))
        clauses.append(
            ClauseInfo(
                category=str(item.get("category") or "Other").strip(),
                title=title,
                original_excerpt=str(item.get("original_excerpt") or "").strip(),
                explanation=str(item.get("explanation") or "").strip(),
                source=str(item.get("source") or (f"Page {page}" if page else "")).strip(),
                page=page,
            )
        )

    payments: List[PaymentTerm] = []
    for item in data.get("payment_terms") or []:
        if not isinstance(item, dict) or not str(item.get("item") or "").strip():
            continue
        page = coerce_page(item.get("page"))
        payments.append(
            PaymentTerm(
                item=str(item["item"]).strip(),
                amount=str(item.get("amount") or "Not specified").strip(),
                currency=str(item.get("currency") or "").strip(),
                frequency=str(item.get("frequency") or "Not specified").strip(),
                due_date=str(item.get("due_date") or "Not specified").strip(),
                penalty=str(item.get("penalty") or "").strip(),
                additional_charges=str(item.get("additional_charges") or "").strip(),
                refund_conditions=str(item.get("refund_conditions") or "").strip(),
                source=str(item.get("source") or (f"Page {page}" if page else "")).strip(),
                page=page,
            )
        )

    obligations: List[ObligationInfo] = []
    for item in data.get("obligations") or []:
        if not isinstance(item, dict) or not str(item.get("obligation") or "").strip():
            continue
        page = coerce_page(item.get("page"))
        obligations.append(
            ObligationInfo(
                party=str(item.get("party") or "Not specified").strip(),
                obligation=str(item["obligation"]).strip(),
                deadline=str(item.get("deadline") or "Not specified").strip(),
                conditions=str(item.get("conditions") or "").strip(),
                consequences=str(item.get("consequences") or "").strip(),
                source=str(item.get("source") or (f"Page {page}" if page else "")).strip(),
                page=page,
            )
        )

    risks: List[RiskItem] = []
    for item in data.get("potential_risks") or []:
        if not isinstance(item, dict):
            continue
        desc = str(item.get("description") or item.get("detail") or "").strip()
        title = str(item.get("title") or "Potential Concern").strip()
        if not desc and not title:
            continue
        page = coerce_page(item.get("page"))
        risks.append(
            RiskItem(
                title=title,
                label=_normalize_label(item.get("label")),
                description=desc,
                why_it_matters=str(item.get("why_it_matters") or "").strip(),
                relevant_clause=str(item.get("relevant_clause") or "").strip(),
                page=page,
                source=str(item.get("source") or (f"Page {page}" if page else "")).strip(),
                suggested_question=str(item.get("suggested_question") or "").strip(),
            )
        )

    return summary_details, parties, dates, clauses, payments, obligations, risks


def _find_excerpt_on_page(pages_by_num: Dict[int, str], page: int, keywords: List[str], fallback: str = "") -> str:
    """Find a short verbatim excerpt from the matching page containing any keyword."""
    text = (pages_by_num.get(page) or "").strip()
    if not text:
        return fallback[:220]

    lines = [" ".join(line.split()) for line in text.splitlines() if line.strip()]
    clean_keys = [k.lower() for k in keywords if k and len(k.strip()) >= 3]
    for line in lines:
        low = line.lower()
        if any(key in low for key in clean_keys):
            return line[:220]
    # Fallback to first meaningful line on that page
    for line in lines:
        if len(line) >= 20:
            return line[:220]
    return fallback[:220]


def _clean_clause_label(raw_clause: str, fallback: str) -> str:
    """Avoid generic repeated labels like 'Page 1' or 'p.1'."""
    cleaned = (raw_clause or "").strip()
    if not cleaned:
        return fallback
    low = cleaned.lower()
    if low.startswith("page ") and len(low) <= 10:
        return fallback
    if low.startswith("p.") and len(low) <= 8:
        return fallback
    # Strip leading "Page N - " prefix if present so badge stays clean
    parts = [p.strip() for p in cleaned.split("-", 1)]
    if len(parts) == 2 and parts[0].lower().startswith("page "):
        return parts[1] or fallback
    return cleaned


def _build_source_references(
    result: ContractAnalysisResult,
    *,
    pages: Optional[List[PageContent]] = None,
    source_type: str = "PDF",
) -> List[SourceReference]:
    """Aggregate deduplicated, meaningful source citations with verbatim excerpts."""
    seen = set()
    refs: List[SourceReference] = []
    pages_by_num: Dict[int, str] = {p.page: p.text for p in (pages or [])}
    doc_name = result.filename or result.document_id

    def _add(
        page: Optional[int],
        section_title: str,
        clause_name: str,
        note: str,
        excerpt_hint: str = "",
        keywords: Optional[List[str]] = None,
        score: Optional[float] = None,
    ) -> None:
        if not page or page < 1:
            return
        clean_clause = _clean_clause_label(clause_name, section_title)
        clean_section = (section_title or "Contract Clause").strip()
        dedup_key = (page, clean_section.lower(), clean_clause.lower())
        if dedup_key in seen:
            return
        seen.add(dedup_key)

        excerpt = (
            excerpt_hint.strip()[:220]
            if excerpt_hint and len(excerpt_hint.strip()) >= 15
            else _find_excerpt_on_page(
                pages_by_num,
                page,
                keywords or [clean_clause, clean_section, note],
                fallback=note,
            )
        )
        refs.append(
            SourceReference(
                document_id=result.document_id,
                document_name=doc_name,
                source_type=source_type.upper(),
                page=page,
                page_number=page,
                section_title=clean_section,
                clause_name=clean_clause,
                topic=clean_clause,
                clause=clean_clause,
                section=clean_section,
                excerpt=excerpt,
                note=note,
                relevance_score=score,
                chunk_id=f"{result.document_id}:p{page}:r{len(refs) + 1}",
            )
        )

    for cl in result.clauses:
        _add(
            cl.page,
            cl.category,
            cl.title,
            cl.explanation or cl.title,
            excerpt_hint=cl.original_excerpt,
            keywords=[cl.title, cl.category],
        )
    for pm in result.payment_terms:
        _add(
            pm.page,
            "Payment Terms",
            pm.item,
            f"{pm.item}: {pm.amount}",
            keywords=[pm.item, pm.amount],
        )
    for d in result.important_dates:
        _add(
            d.page,
            "Important Dates",
            d.label,
            f"{d.label}: {d.date}",
            keywords=[d.label, d.date],
        )
    for p in result.parties:
        _add(
            p.page,
            "Parties Involved",
            f"{p.name} ({p.role})",
            p.responsibilities or p.role,
            keywords=[p.name, p.role],
        )
    for ob in result.obligations:
        _add(
            ob.page,
            "Obligations",
            f"{ob.party} Obligation",
            ob.obligation[:160],
            keywords=[ob.party, ob.obligation[:30]],
        )
    for r in result.potential_risks:
        _add(
            r.page,
            "Review Flags",
            r.relevant_clause or r.title,
            r.description or r.title,
            keywords=[r.relevant_clause, r.title],
        )

    return sorted(refs, key=lambda item: (item.page, item.section_title, item.clause_name))


def _derive_condition_lists(
    clauses: List[ClauseInfo],
) -> tuple[List[Dict[str, Any]], List[Dict[str, Any]]]:
    confidentiality: List[Dict[str, Any]] = []
    termination: List[Dict[str, Any]] = []
    for cl in clauses:
        cat = cl.category.lower()
        entry = {
            "title": cl.title,
            "detail": cl.explanation or cl.original_excerpt,
            "source": cl.source,
            "page": cl.page,
        }
        if "confidential" in cat or "privacy" in cat or "nda" in cat:
            confidentiality.append(entry)
        if "terminat" in cat or "cancel" in cat or "exit" in cat:
            termination.append(entry)
    return confidentiality, termination


def _build_sections_from_pages(pages: List[PageContent]) -> List[Dict[str, Any]]:
    sections: List[Dict[str, Any]] = []
    for p in pages:
        excerpt = (p.text or "").strip()
        if not excerpt:
            continue
        sections.append(
            {
                "id": f"SEC-{p.page}",
                "title": f"Page {p.page}",
                "category": "Contract Text",
                "page": p.page,
                "content": excerpt[:2000],
            }
        )
    return sections


def _build_checklist(result: ContractAnalysisResult) -> List[Dict[str, Any]]:
    checklist: List[Dict[str, Any]] = []
    idx = 1
    for risk in result.potential_risks[:8]:
        checklist.append(
            {
                "id": f"CHK-{idx}",
                "title": risk.title,
                "category": risk.label,
                "detail": risk.suggested_question or risk.description,
                "source": risk.source,
            }
        )
        idx += 1
    return checklist


class LandLordAIService:
    """High-level orchestrator for Member 3's AI & Document Intelligence pipelines."""

    def __init__(
        self,
        *,
        llm_client: Optional[GroqLLMClient] = None,
        embedder: Optional[EmbeddingProvider] = None,
        vectorstore: Optional[ChromaVectorStore] = None,
        top_k: int = 5,
    ) -> None:
        self.llm_client = llm_client or GroqLLMClient()
        self.embedder: EmbeddingProvider = embedder or SentenceTransformerEmbedder()
        self.vectorstore = vectorstore or get_vectorstore()
        self.chatbot = ContractRAGChatbot(
            vectorstore=self.vectorstore,
            embedder=self.embedder,
            llm_client=self.llm_client,
            top_k=top_k,
        )

    def index_document_pages(
        self,
        *,
        document_id: str,
        pages: List[PageContent],
        user_id: str = "",
    ) -> int:
        """Chunk, embed, and store a contract's pages in ChromaDB."""
        chunks = chunk_pages(pages, document_id=document_id, user_id=user_id)
        if not chunks:
            return 0
        embeddings = self.embedder.embed_documents([c.text for c in chunks])
        return self.vectorstore.upsert_chunks(
            document_id=document_id,
            chunks=chunks,
            embeddings=embeddings,
            user_id=user_id,
            replace_existing=True,
        )

    def analyze_contract(
        self,
        pages: Any,
        document_id: str,
        user_id: str = "",
        *,
        filename: str = "",
        language: str = "en",
        index_for_rag: bool = True,
    ) -> ContractAnalysisResult:
        """Run full structured contract analysis and optionally index chunks in ChromaDB."""
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            raise ValueError("document_id is required for contract analysis.")

        page_list = normalize_pages(pages)
        if not page_list:
            return ContractAnalysisResult(
                document_id=clean_doc_id,
                filename=filename,
                language=language,
                provider="groq",
                summary="No extractable text was found in this document.",
                disclaimer=LEGAL_DISCLAIMER,
            )

        # Single consolidated Groq call cuts token usage ~5x and avoids free-tier TPM 429 limits.
        context = format_pages_for_prompt(page_list)
        raw_payload = self.llm_client.complete_json(
            system_prompt=_CONSOLIDATED_ANALYSIS_PROMPT,
            user_prompt=f"Document filename: {filename or 'contract'}\n\nContract text:\n{context}",
            language=language,
            max_tokens=4096,
        )
        (
            summary_details,
            parties,
            important_dates,
            clauses,
            payment_terms,
            obligations,
            potential_risks,
        ) = _parse_consolidated_payload(raw_payload)

        confidentiality, termination = _derive_condition_lists(clauses)

        result = ContractAnalysisResult(
            document_id=clean_doc_id,
            filename=filename,
            language=language,
            provider="groq",
            summary=summary_details.short_summary or summary_details.detailed_summary,
            summary_details=summary_details,
            parties=parties,
            important_dates=important_dates,
            payment_terms=payment_terms,
            clauses=clauses,
            obligations=obligations,
            confidentiality_conditions=confidentiality,
            termination_conditions=termination,
            potential_risks=potential_risks,
            sections=_build_sections_from_pages(page_list),
            glossary=summary_details.glossary,
            disclaimer=LEGAL_DISCLAIMER,
        )
        source_type = (filename.rsplit(".", 1)[-1].upper() if filename and "." in filename else "PDF")
        result.source_references = _build_source_references(result, pages=page_list, source_type=source_type)
        result.checklist = _build_checklist(result)

        if index_for_rag:
            try:
                self.index_document_pages(
                    document_id=clean_doc_id,
                    pages=page_list,
                    user_id=user_id,
                )
            except (EmbeddingError, VectorStoreError) as exc:
                logger.warning(
                    "RAG indexing skipped for %s due to vector/embedding error (%s).",
                    clean_doc_id,
                    type(exc).__name__,
                )

        return result

    def answer_question(
        self,
        document_id: str,
        user_id: Optional[str],
        question: str,
        *,
        language: str = "en",
        history: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Answer a user question grounded strictly in the owned document's chunks."""
        rag_answer = self.chatbot.answer_question(
            document_id=document_id,
            user_id=user_id,
            question=question,
            language=language,
            history=history,
        )
        return rag_answer.model_dump()

    def compare_contracts(
        self,
        document1_pages: Any,
        document2_pages: Any,
        user_id: str = "",
        *,
        original_filename: str = "original",
        revised_filename: str = "revised",
        language: str = "en",
    ) -> Dict[str, Any]:
        """Compare two contracts using difflib + Groq plain-English explanations."""
        _ = user_id  # Reserved for audit scoping once route passes user_id
        pages1 = normalize_pages(document1_pages)
        pages2 = normalize_pages(document2_pages)
        comparison = compare_contract_pages(
            pages1,
            pages2,
            original_filename=original_filename,
            revised_filename=revised_filename,
            llm_client=self.llm_client,
            language=language,
        )
        return comparison.model_dump()

    def generate_analysis_report(
        self,
        document_id: str,
        analysis_data: Union[ContractAnalysisResult, Dict[str, Any]],
    ) -> io.BytesIO:
        """Generate an in-memory PDF analysis report."""
        return _generate_pdf_report(document_id, analysis_data)

    def delete_vector_embeddings(self, document_id: str) -> Dict[str, Any]:
        """Delete ChromaDB embeddings associated with `document_id`."""
        return self.vectorstore.delete_document_chunks(document_id)


class LandLordAIProvider(AIProviderInterface):
    """Concrete implementation of Member 2's AIProviderInterface."""

    provider_name = "landlordai_groq_rag"

    def __init__(
        self,
        *,
        llm_client: Optional[GroqLLMClient] = None,
        embedder: Optional[EmbeddingProvider] = None,
        vectorstore: Optional[ChromaVectorStore] = None,
    ) -> None:
        self.service = LandLordAIService(
            llm_client=llm_client,
            embedder=embedder,
            vectorstore=vectorstore,
        )

    def extract_text(
        self,
        *,
        document_id: str,
        file_bytes: bytes,
        mime_type: str,
        filename: str,
        ocr_enabled: bool = False,
    ) -> Dict[str, Any]:
        extracted = extract_document(
            file_bytes=file_bytes,
            mime_type=mime_type,
            filename=filename,
            ocr_enabled=ocr_enabled,
            auto_ocr=True,
        )
        logger.info(
            "Extracted text for %s (pages=%d, method=%s, ocr_used=%s).",
            document_id,
            extracted.total_pages,
            extracted.extraction_method,
            extracted.ocr_used,
        )
        return {
            "text": extracted.combined_text,
            "pages": extracted.total_pages,
            "page_items": [{"page": p.page, "text": p.text} for p in extracted.pages],
            "ocr_used": extracted.ocr_used,
            "extraction_method": extracted.extraction_method,
            "warnings": extracted.warnings,
        }

    def analyze_contract(
        self,
        *,
        document_id: str,
        text: str,
        filename: str,
        language: str = "en",
        user_id: str = "",
    ) -> Dict[str, Any]:
        result = self.service.analyze_contract(
            pages=text,
            document_id=document_id,
            user_id=user_id,
            filename=filename,
            language=language,
            index_for_rag=True,
        )
        data = result.to_backend_dict()
        data["provider"] = self.provider_name
        return data

    def chat_with_contract(
        self,
        *,
        document_id: str,
        question: str,
        language: str = "en",
        analysis: Optional[Dict[str, Any]] = None,
        history: Optional[List[Dict[str, Any]]] = None,
        user_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        _ = analysis  # Grounding strictly uses ChromaDB retrieved document chunks
        reply = self.service.answer_question(
            document_id=document_id,
            user_id=user_id,
            question=question,
            language=language,
            history=history,
        )
        reply["provider"] = self.provider_name
        return reply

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
        ext1 = extract_document(file1_bytes, file1_mime, filename=file1_name, auto_ocr=True)
        ext2 = extract_document(file2_bytes, file2_mime, filename=file2_name, auto_ocr=True)
        return self.service.compare_contracts(
            document1_pages=ext1.pages,
            document2_pages=ext2.pages,
            original_filename=file1_name,
            revised_filename=file2_name,
        )

    def delete_vector_embeddings(self, document_id: str) -> Dict[str, Any]:
        return self.service.delete_vector_embeddings(document_id)

    def delete_third_party_files(
        self,
        document_id: str,
        external_file_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if not external_file_refs:
            return {
                "ok": True,
                "status": "no_external_files",
                "detail": "Groq chat completions do not persist external files.",
            }
        return {
            "ok": True,
            "status": "no_provider_file_storage",
            "detail": (
                f"Recorded refs for {document_id} are not managed by Groq Files API; "
                "manual review recommended if another provider uploaded files."
            ),
        }


# Convenience module-level functions matching the coordinated service interface
_default_service: Optional[LandLordAIService] = None


def _get_service() -> LandLordAIService:
    global _default_service
    if _default_service is None:
        _default_service = LandLordAIService()
    return _default_service


def analyze_contract(
    pages: Any,
    document_id: str,
    user_id: str = "",
    *,
    filename: str = "",
    language: str = "en",
) -> ContractAnalysisResult:
    """Module-level wrapper for structured contract analysis."""
    return _get_service().analyze_contract(
        pages=pages,
        document_id=document_id,
        user_id=user_id,
        filename=filename,
        language=language,
    )


def answer_question(
    document_id: str,
    user_id: Optional[str],
    question: str,
    *,
    language: str = "en",
    history: Optional[List[Dict[str, Any]]] = None,
) -> Dict[str, Any]:
    """Module-level wrapper for RAG contract Q&A."""
    return _get_service().answer_question(
        document_id=document_id,
        user_id=user_id,
        question=question,
        language=language,
        history=history,
    )


def compare_contracts(
    document1_pages: Any,
    document2_pages: Any,
    user_id: str = "",
    *,
    original_filename: str = "original",
    revised_filename: str = "revised",
) -> Dict[str, Any]:
    """Module-level wrapper for contract version comparison."""
    return _get_service().compare_contracts(
        document1_pages=document1_pages,
        document2_pages=document2_pages,
        user_id=user_id,
        original_filename=original_filename,
        revised_filename=revised_filename,
    )


def generate_analysis_report(
    document_id: str,
    analysis_data: Union[ContractAnalysisResult, Dict[str, Any]],
) -> io.BytesIO:
    """Module-level wrapper for ReportLab PDF report generation."""
    return _generate_pdf_report(document_id, analysis_data)
