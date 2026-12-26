"""Comprehensive tests for comparison diff fix, source refs, multilingual summaries,
persistent chat history, universal extraction, voice fallback, and strict auth validation.
"""

from __future__ import annotations

import io
import json
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest

from app.ai.analysis.llm_client import GroqLLMClient
from app.ai.comparison import compare_contract_pages
from app.ai.extraction import extract_any_document
from app.ai.rag import ChromaVectorStore
from app.ai.schemas.analysis_schema import (
    ClauseInfo,
    ContractAnalysisResult,
    ImportantDate,
    PageContent,
    PaymentTerm,
)
from app.ai.services.ai_service import LandLordAIProvider, _build_source_references
from app.ai.voice import VoiceTranscriptionError, synthesize_speech, transcribe_audio
from app.ai_integration.service import set_ai_provider
from app.schemas.auth import validate_strict_email, validate_strong_password
from app.tests.conftest import make_sample_pdf, register_and_login
from app.tests.test_ai_rag import _FakeChromaClient, _KeywordEmbedder


def _mock_llm(payload: dict) -> GroqLLMClient:
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )
    return GroqLLMClient(api_key="dummy", sdk_client=sdk)


# ---------------------------------------------------------------------------
# 1. Contract comparison: updated_text populated & word-level diff highlighting
# ---------------------------------------------------------------------------
def test_comparison_rental_agreements_updated_text_and_word_highlight():
    contract_a = [
        PageContent(
            page=1,
            text=(
                "Section 1: Monthly Rent\nThe tenant shall pay ₹18,000 per month.\n\n"
                "Section 2: Security Deposit\nThe security deposit is ₹50,000.\n\n"
                "Section 3: Notice Period\nNotice period is one month.\n\n"
                "Section 4: Old Clause\nNo visitors after 10 PM."
            ),
        )
    ]
    contract_b = [
        PageContent(
            page=1,
            text=(
                "Section 1: Monthly Rent\nThe tenant shall pay ₹20,000 per month.\n\n"
                "Section 2: Security Deposit\nThe security deposit is ₹60,000.\n\n"
                "Section 3: Notice Period\nNotice period is two months.\n\n"
                "Section 5: Parking\nOne covered parking spot is included."
            ),
        )
    ]
    llm = _mock_llm(
        {
            "overview": "Rent, deposit, and notice period changed.",
            "explanations": [
                {
                    "id": "CHG-1",
                    "category": "payment_amount",
                    "explanation": "Monthly rent increased by ₹2,000.",
                    "impact": "Higher monthly financial obligation.",
                }
            ],
        }
    )

    result = compare_contract_pages(contract_a, contract_b, llm_client=llm)
    assert result.summary["modified"] >= 3
    rent_change = result.changes[0]
    assert rent_change.change_type == "MODIFIED"
    assert rent_change.updated_text, "updated_text MUST NOT be empty for MODIFIED clauses"
    assert "₹18,000" in rent_change.original_text
    assert "₹20,000" in rent_change.updated_text
    assert rent_change.original_page == 1
    assert rent_change.updated_page == 1
    assert rent_change.page_ref == "Page 1"

    # Word-level diff highlights ONLY changed words, preserving surrounding text
    removed = [t["text"] for t in rent_change.original_tokens if t["kind"] == "removed"]
    added = [t["text"] for t in rent_change.updated_tokens if t["kind"] == "added"]
    equal = [t["text"] for t in rent_change.updated_tokens if t["kind"] == "equal"]
    assert any("18,000" in s for s in removed)
    assert any("20,000" in s for s in added)
    assert any("The tenant shall pay" in s for s in equal)


# ---------------------------------------------------------------------------
# 2. Source references: deduplicated, meaningful, real excerpts
# ---------------------------------------------------------------------------
def test_source_references_are_deduplicated_and_meaningful():
    pages = [
        PageContent(
            page=1,
            text="Monthly Rent\nThe tenant agrees to pay monthly rent of ₹20,000 on the 1st.",
        )
    ]
    analysis = ContractAnalysisResult(
        document_id="DOC-REF1",
        filename="Rental_Agreement.pdf",
        clauses=[
            ClauseInfo(category="Payment", title="Rent Payment", source="Page 1", page=1),
            ClauseInfo(category="Payment", title="Rent Payment", source="p.1", page=1),
        ],
        payment_terms=[
            PaymentTerm(item="Monthly Rent", amount="₹20,000", page=1, source="Page 1"),
        ],
        important_dates=[
            ImportantDate(label="Start Date", date="2027-01-01", page=1, source="Page 1"),
        ],
    )
    refs = _build_source_references(analysis, pages=pages, source_type="PDF")
    assert len(refs) == 3  # duplicate Rent Payment collapsed
    for r in refs:
        assert r.document_name == "Rental_Agreement.pdf"
        assert r.page_number == 1
        assert r.clause_name.lower() != "page 1"
        assert r.excerpt
        assert r.chunk_id.startswith("DOC-REF1:p1:")


# ---------------------------------------------------------------------------
# 3. Universal extraction (.txt, .md, .csv, .xlsx, .pptx, image OCR)
# ---------------------------------------------------------------------------
def test_universal_extraction_all_text_office_and_image_formats():
    # TXT
    txt_res = extract_any_document(b"Lease rent is INR 18,000.", filename="notes.txt")
    assert txt_res["file_type"] == "txt"
    assert "18,000" in txt_res["units"][0]["text"]

    # Markdown
    md_res = extract_any_document(b"# Rent\nMonthly rent INR 20,000\n\n# Deposit\nINR 50,000", filename="terms.md")
    assert md_res["file_type"] == "md"
    assert len(md_res["units"]) == 2

    # CSV
    csv_bytes = b"Item,Amount,Frequency\nRent,INR 20000,Monthly\nDeposit,INR 60000,One-time\n"
    csv_res = extract_any_document(csv_bytes, filename="payments.csv")
    assert csv_res["file_type"] == "csv"
    assert csv_res["units"][0]["sheet_name"] == "CSV"
    assert "INR 20000" in csv_res["units"][0]["text"]

    # XLSX
    pd = pytest.importorskip("pandas")
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as writer:
        pd.DataFrame({"Fee": ["Late Fee"], "Value": ["INR 500/day"]}).to_excel(
            writer, sheet_name="Penalties", index=False
        )
    xlsx_res = extract_any_document(buf.getvalue(), filename="fees.xlsx")
    assert xlsx_res["file_type"] == "xlsx"
    assert xlsx_res["units"][0]["sheet_name"] == "Penalties"
    assert "Late Fee" in xlsx_res["units"][0]["text"]

    # PPTX
    pptx = pytest.importorskip("pptx")
    prs = pptx.Presentation()
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = "Lease Terms Summary"
    slide.placeholders[1].text = "Notice period is two months."
    pbuf = io.BytesIO()
    prs.save(pbuf)
    pptx_res = extract_any_document(pbuf.getvalue(), filename="summary.pptx")
    assert pptx_res["file_type"] == "pptx"
    assert pptx_res["units"][0]["slide_number"] == 1
    assert "two months" in pptx_res["units"][0]["text"]

    # PNG OCR (mocked Tesseract)
    with patch("app.ai.extraction.image_ocr.ocr_image_bytes", return_value="Scanned rent INR 18,000"):
        img_res = extract_any_document(b"\x89PNG\r\n\x1a\nfake", filename="scan.png")
    assert img_res["file_type"] == "png"
    assert img_res["extracted"].ocr_used is True
    assert "18,000" in img_res["units"][0]["text"]


# ---------------------------------------------------------------------------
# 4. Multilingual summarization (6 languages) + Persistent Chat History
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("lang_code", ["en", "te", "hi", "ta", "kn", "ml"])
def test_multilingual_summary_endpoint_all_six_languages(test_env, lang_code):
    client = test_env["client"]
    user = register_and_login(client, email=f"ml_{lang_code}@example.com")

    llm = _mock_llm(
        {
            "text": f"Summary in {lang_code}: Monthly rent is ₹18,000.",
            "sections": {"overview": f"Rent ₹18,000 ({lang_code})"},
        }
    )
    store = ChromaVectorStore(in_memory=True, client=_FakeChromaClient())
    store._collection = store._client.get_or_create_collection(f"ml_{lang_code}")
    set_ai_provider(LandLordAIProvider(llm_client=llm, embedder=_KeywordEmbedder(), vectorstore=store))

    up = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("lease.pdf", make_sample_pdf("Monthly rent INR 18,000"), "application/pdf")},
    )
    doc_id = up.json()["document_id"]
    run = client.post(f"/api/analysis/{doc_id}/run", headers=user["headers"], json={"language": "en"})
    assert run.status_code == 200

    res = client.post(
        f"/api/analysis/{doc_id}/summary",
        headers=user["headers"],
        json={"language": lang_code},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert body["language"] == lang_code
    assert "₹18,000" in body["text"]

    # Second call returns cached entry
    cached = client.post(
        f"/api/analysis/{doc_id}/summary",
        headers=user["headers"],
        json={"language": lang_code},
    )
    assert cached.status_code == 200
    assert cached.json()["cached"] is True


def test_persistent_chat_conversations_crud_and_user_isolation(test_env):
    client = test_env["client"]
    user_a = register_and_login(client, email="chata@example.com")
    user_b = register_and_login(client, email="chatb@example.com")

    up = client.post(
        "/api/documents/upload",
        headers=user_a["headers"],
        files={"file": ("rental.pdf", make_sample_pdf("Monthly rent INR 20,000"), "application/pdf")},
    )
    doc_id = up.json()["document_id"]

    # Create conversation
    created = client.post(
        "/api/chat/conversations",
        headers=user_a["headers"],
        json={"title": "Rental Terms Q&A", "document_ids": [doc_id], "language": "auto"},
    )
    assert created.status_code == 201, created.text
    conv_id = created.json()["conversation_id"]

    # List & search
    listed = client.get("/api/chat/conversations?q=Rental", headers=user_a["headers"])
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    # User B CANNOT read, rename, or delete User A's conversation
    assert client.get(f"/api/chat/conversations/{conv_id}", headers=user_b["headers"]).status_code == 404
    assert (
        client.patch(
            f"/api/chat/conversations/{conv_id}",
            headers=user_b["headers"],
            json={"title": "Hacked"},
        ).status_code
        == 404
    )
    assert client.delete(f"/api/chat/conversations/{conv_id}", headers=user_b["headers"]).status_code == 404

    # Rename & delete by owner
    renamed = client.patch(
        f"/api/chat/conversations/{conv_id}",
        headers=user_a["headers"],
        json={"title": "Updated Rent Chat"},
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "Updated Rent Chat"

    deleted = client.delete(f"/api/chat/conversations/{conv_id}", headers=user_a["headers"])
    assert deleted.status_code == 200
    assert client.get(f"/api/chat/conversations/{conv_id}", headers=user_a["headers"]).status_code == 404


# ---------------------------------------------------------------------------
# 5. Voice STT & TTS fallback
# ---------------------------------------------------------------------------
def test_voice_transcription_and_tts_fallback():
    mock_sdk = MagicMock()
    mock_sdk.audio.transcriptions.create.return_value = SimpleNamespace(
        text="What is the monthly rent?", language="en"
    )
    stt = transcribe_audio(b"fake-wav-data", filename="voice.wav", content_type="audio/wav", sdk_client=mock_sdk)
    assert stt["text"] == "What is the monthly rent?"

    with pytest.raises(VoiceTranscriptionError):
        transcribe_audio(b"", filename="empty.wav", content_type="audio/wav", sdk_client=mock_sdk)

    with pytest.raises(VoiceTranscriptionError):
        transcribe_audio(b"data", filename="bad.exe", content_type="application/octet-stream", sdk_client=mock_sdk)

    # Non-English triggers honest browser SpeechSynthesis fallback
    hi_tts = synthesize_speech("मासिक किराया ₹20,000 है।", language="hi")
    assert hi_tts["fallback_to_browser"] is True

    # Terms-required error triggers graceful browser fallback
    failing_tts_sdk = MagicMock()
    failing_tts_sdk.audio.speech.create.side_effect = RuntimeError("model_terms_required")
    en_tts = synthesize_speech("The rent is $2,000.", language="en", sdk_client=failing_tts_sdk)
    assert en_tts["fallback_to_browser"] is True
    assert "terms acceptance" in en_tts["reason"].lower()


def test_speech_transcribe_endpoint_multilingual(test_env, monkeypatch):
    client = test_env["client"]
    user = register_and_login(client, email="speech@example.com")

    def fake_transcribe(audio_bytes, *, filename="recording.webm", content_type="audio/webm", language=None, model=None, sdk_client=None):
        assert model == "whisper-large-v3"
        assert language is None  # auto-detect
        return {
            "text": "నెలవారీ అద్దె ఎంత?",
            "language": "te",
            "detected_language": "te",
            "model": "whisper-large-v3",
            "provider": "groq",
        }

    monkeypatch.setattr("app.ai.routes.voice_routes.transcribe_audio", fake_transcribe)
    resp = client.post(
        "/api/speech/transcribe",
        headers=user["headers"],
        files={"audio": ("question.webm", b"fake-webm-bytes", "audio/webm")},
        data={"language": "auto"},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["success"] is True
    assert body["text"] == "నెలవారీ అద్దె ఎంత?"
    assert body["language"] == "te"
    assert body["model"] == "whisper-large-v3"


@pytest.mark.parametrize(
    "sample_text,raw_lang,expected_code",
    [
        ("నెలవారీ అద్దె ఎంత?", "telugu", "te"),
        ("मासिक किराया कितना है?", "hindi", "hi"),
        ("ماہانہ کرایہ کتنا ہے؟", "urdu", "ur"),
        ("ತಿಂಗಳ ಬಾಡಿಗೆ ಎಷ್ಟು?", "kannada", "kn"),
        ("மாதாந்திர வாடகை எவ்வளவு?", "tamil", "ta"),
        ("What is the monthly rent?", "english", "en"),
        ("నెలవారీ అద్దె ఎంత?", "hindi", "te"),  # Script consistency protects Telugu from Hindi mislabel
    ],
)
def test_whisper_multilingual_language_detection_and_script_preservation(sample_text, raw_lang, expected_code):
    mock_sdk = MagicMock()
    mock_sdk.audio.transcriptions.create.return_value = SimpleNamespace(
        text=sample_text, language=raw_lang
    )
    res = transcribe_audio(
        b"fake-webm-data",
        filename="voice.webm",
        content_type="audio/webm",
        language=None,
        model="whisper-large-v3",
        sdk_client=mock_sdk,
    )
    assert res["text"] == sample_text
    assert res["language"] == expected_code
    call_kwargs = mock_sdk.audio.transcriptions.create.call_args.kwargs
    assert "language" not in call_kwargs

    # Explicit language correction passes exact ISO code to Groq
    transcribe_audio(
        b"fake-webm-data",
        filename="voice.webm",
        content_type="audio/webm",
        language="te",
        model="whisper-large-v3",
        sdk_client=mock_sdk,
    )
    retry_kwargs = mock_sdk.audio.transcriptions.create.call_args.kwargs
    assert retry_kwargs["language"] == "te"


# ---------------------------------------------------------------------------
# 6. Strict Email & Password Validation
# ---------------------------------------------------------------------------
@pytest.mark.parametrize("good_email", ["user@gmail.com", "student@example.com", "user.name@company.in", "a@sub.org.uk"])
def test_valid_emails_accepted(good_email):
    assert validate_strict_email(good_email) == good_email.lower()


@pytest.mark.parametrize(
    "bad_email",
    ["", "user", "user@", "@gmail.com", "user@gmail", "user gmail@gmail.com", "user@@gmail.com", "a..b@gmail.com"],
)
def test_invalid_emails_rejected(bad_email):
    with pytest.raises(ValueError):
        validate_strict_email(bad_email)


@pytest.mark.parametrize(
    "weak_password",
    [
        "Short1!",           # < 12 chars
        "alllowercase123!",  # no uppercase
        "ALLUPPERCASE123!",  # no lowercase
        "NoNumbersHere!!!",  # no digit
        "NoSpecialChar123",  # no special
        "Has Space 123!Aa",  # whitespace
        "123456789012345",   # all numeric
        "abcdefghijklmno",   # all alphabetic
    ],
)
def test_weak_passwords_rejected(weak_password):
    with pytest.raises(ValueError):
        validate_strong_password(weak_password)


def test_strong_password_accepted_without_trimming():
    pw = "StrongPass123!@#"
    assert validate_strong_password(pw) == pw
