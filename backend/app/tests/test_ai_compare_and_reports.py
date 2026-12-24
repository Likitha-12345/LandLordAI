"""Unit and FastAPI integration tests for comparison, PDF report generation, and AI service."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.ai.analysis.llm_client import GroqAPIError, GroqLLMClient
from app.ai.comparison import compare_contract_pages
from app.ai.rag import ChromaVectorStore
from app.ai.reports import generate_analysis_report_bytes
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
from app.ai.services import LandLordAIProvider
from app.ai_integration.service import set_ai_provider
from app.tests.conftest import make_sample_pdf, register_and_login
from app.tests.test_ai_rag import _FakeChromaClient, _KeywordEmbedder


def _make_real_pdf(text: str) -> bytes:
    try:
        import fitz

        doc = fitz.open()
        page = doc.new_page()
        page.insert_text((72, 72), text)
        data = doc.tobytes()
        doc.close()
        return data
    except ImportError:
        return make_sample_pdf(text)


def _mock_groq(payload: dict) -> GroqLLMClient:
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )
    return GroqLLMClient(api_key="dummy", sdk_client=sdk)


def test_compare_contracts_detects_added_deleted_modified_and_separates_ai():
    v1 = [
        PageContent(
            page=1,
            text=(
                "Section 1: Rent\nMonthly rent shall be $2,000 due on the 1st.\n\n"
                "Section 2: Pets\nNo pets are permitted on the premises."
            ),
        )
    ]
    v2 = [
        PageContent(
            page=1,
            text=(
                "Section 1: Rent\nMonthly rent shall be $2,300 due on the 1st.\n\n"
                "Section 3: Late Fee\nA late fee of $100 applies after 5 days."
            ),
        )
    ]
    llm = _mock_groq(
        {
            "overview": "Monthly rent increased by $300 and a new late fee replaced the pets rule.",
            "explanations": [
                {
                    "id": "CHG-1",
                    "category": "payment_amount",
                    "explanation": "Monthly rent increased from $2,000 to $2,300.",
                }
            ],
        }
    )

    result = compare_contract_pages(
        v1,
        v2,
        original_filename="lease_v1.pdf",
        revised_filename="lease_v2.pdf",
        llm_client=llm,
    )
    assert result.summary["total_changes"] >= 1
    assert result.summary["modified"] >= 1
    assert result.provider == "difflib+groq"
    first = result.changes[0]
    assert "$2,000" in first.original_text
    assert "$2,300" in first.revised_text
    assert first.diff_excerpt
    assert first.explanation_source == "ai_generated"
    assert "300" in first.ai_explanation


def test_compare_contracts_falls_back_gracefully_on_groq_error():
    v1 = [PageContent(page=1, text="Monthly rent is $1,500.")]
    v2 = [PageContent(page=1, text="Monthly rent is $1,750.")]

    failing_llm = MagicMock(spec=GroqLLMClient)
    failing_llm.complete_json.side_effect = GroqAPIError("Simulated outage")

    result = compare_contract_pages(v1, v2, llm_client=failing_llm)
    assert result.provider == "difflib"
    assert result.summary["modified"] == 1
    assert result.changes[0].explanation_source == "diff_only"
    assert "$1,750" in result.changes[0].revised_text


def test_generate_pdf_report_contains_valid_pdf_and_escapes_xml():
    analysis = ContractAnalysisResult(
        document_id="DOC-TEST123",
        filename="Lease & Terms <2027>.pdf",
        summary="Plain English summary for Rent & Deposit.",
        summary_details=ContractSummary(
            short_summary="Short summary.",
            detailed_summary="Detailed summary with <special> & chars.",
            contract_purpose="Residential lease",
            main_terms_and_conditions=["Pay on 1st", "30 days notice"],
        ),
        parties=[
            PartyInfo(name="A & B LLC", role="Landlord", responsibilities="Maintain unit", page=1)
        ],
        important_dates=[
            ImportantDate(label="Start Date", date="2027-01-01", page=1)
        ],
        payment_terms=[
            PaymentTerm(item="Rent", amount="INR 25,000", frequency="Monthly", page=1)
        ],
        clauses=[
            ClauseInfo(category="Termination", title="Exit Notice", explanation="30 days", page=2)
        ],
        obligations=[
            ObligationInfo(party="Tenant", obligation="Keep unit clean", deadline="Ongoing", page=1)
        ],
        potential_risks=[
            RiskItem(
                title="Late fee unclear",
                label="Unclear",
                description="Late fee cap not stated.",
                why_it_matters="Charges could accumulate.",
                relevant_clause="Section 3",
                page=2,
                suggested_question="Is there a maximum late fee cap?",
            )
        ],
        source_references=[SourceReference(page=1, clause="Section 1", note="Rent amount")],
        disclaimer=LEGAL_DISCLAIMER,
    )

    pdf_bytes = generate_analysis_report_bytes("DOC-TEST123", analysis)
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000


def test_provider_integration_with_fastapi_backend(test_env):
    client = test_env["client"]
    user = register_and_login(client, email="m3@example.com")

    mock_sdk = MagicMock()

    def _route_completion(**kwargs):
        sys_msg = kwargs["messages"][0]["content"]
        if '"summary_details"' in sys_msg:
            payload = {
                "summary_details": {
                    "short_summary": "1-year lease summary.",
                    "detailed_summary": "Detailed plain-English summary.",
                    "contract_purpose": "Apartment rental",
                    "main_terms_and_conditions": ["Monthly rent $2,000"],
                    "glossary": [{"term": "Lessee", "plain_english": "The tenant."}],
                    "source_pages": [1],
                },
                "parties": [{"name": "Alice", "role": "Landlord", "page": 1}],
                "important_dates": [{"label": "Start", "date": "2027-01-01", "page": 1}],
                "clauses": [{"category": "Termination", "title": "Notice", "explanation": "30 days", "page": 1}],
                "payment_terms": [{"item": "Rent", "amount": "$2,000", "frequency": "Monthly", "page": 1}],
                "obligations": [{"party": "Tenant", "obligation": "Pay rent", "page": 1}],
                "potential_risks": [{"title": "Missing cap", "label": "Needs Review", "description": "No cap.", "page": 1}],
            }
        elif "excerpts" in sys_msg:
            payload = {
                "answer": "Based on Page 1, rent is $2,000 monthly.",
                "cited_pages": [1],
                "clause_references": ["Payment"],
                "not_found_in_document": False,
            }
        else:
            payload = {"overview": "No major differences.", "explanations": []}
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
        )

    mock_sdk.chat.completions.create.side_effect = _route_completion

    fake_store = ChromaVectorStore(in_memory=True, client=_FakeChromaClient())
    fake_store._collection = fake_store._client.get_or_create_collection("integration_test")

    provider = LandLordAIProvider(
        llm_client=GroqLLMClient(api_key="dummy", sdk_client=mock_sdk),
        embedder=_KeywordEmbedder(),
        vectorstore=fake_store,
    )
    set_ai_provider(provider)

    up = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("lease.pdf", _make_real_pdf("Residential lease rent $2000 per month."), "application/pdf")},
    )
    assert up.status_code == 201
    doc_id = up.json()["document_id"]

    # Run analysis via Member 2's existing route
    run_resp = client.post(f"/api/analysis/{doc_id}/run", headers=user["headers"], json={"language": "en"})
    assert run_resp.status_code == 200, run_resp.text
    assert run_resp.json()["provider"] == "landlordai_groq_rag"
    assert run_resp.json()["summary"] == "1-year lease summary."
    assert fake_store.has_document(doc_id) is True

    # Chat via Member 2's existing route
    chat_resp = client.post(
        f"/api/chat/{doc_id}",
        headers=user["headers"],
        json={"question": "What is the monthly rent?", "language": "en"},
    )
    assert chat_resp.status_code == 200, chat_resp.text
    assert "Page 1" in chat_resp.json()["source"]

    # Compare via Member 2's existing route
    cmp_resp = client.post(
        "/api/compare",
        headers=user["headers"],
        files=[
            ("file1", ("v1.pdf", _make_real_pdf("Monthly rent is $2000."), "application/pdf")),
            ("file2", ("v2.pdf", _make_real_pdf("Monthly rent is $2200."), "application/pdf")),
        ],
    )
    assert cmp_resp.status_code == 200, cmp_resp.text
    assert cmp_resp.json()["summary"]["total_changes"] >= 1

    # Delete document triggers Member 3's vector deletion hook automatically
    del_resp = client.delete(f"/api/documents/{doc_id}", headers=user["headers"])
    assert del_resp.status_code == 200
    assert fake_store.has_document(doc_id) is False
