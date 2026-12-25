"""Tests for application-wide language persistence and complete 24-hour document deletion."""

from __future__ import annotations

from datetime import timedelta

import pytest

from app.ai.rag import FAISSVectorStore, chunk_pages
from app.ai.schemas.analysis_schema import PageContent
from app.config import get_settings
from app.database import collections
from app.models.document_models import utc_now
from app.retention.cleanup import run_retention_cleanup
from app.tests.conftest import make_sample_pdf, register_and_login
from app.tests.test_faiss_vectorstore import _SimpleEmbedder


@pytest.mark.parametrize("lang_code", ["en", "te", "hi", "ta", "kn", "ml"])
def test_user_preferred_language_persists_in_mongodb_across_login_and_me(test_env, lang_code):
    client = test_env["client"]
    email = f"lang_{lang_code}@example.com"
    password = "StrongPassword123!"
    user = register_and_login(client, email=email, password=password)

    # Default is 'en'
    me1 = client.get("/api/auth/me", headers=user["headers"])
    assert me1.status_code == 200
    assert me1.json()["preferred_language"] == "en"

    # Update preferred_language via PATCH /api/auth/language
    upd = client.patch(
        "/api/auth/language",
        headers=user["headers"],
        json={"preferred_language": lang_code},
    )
    assert upd.status_code == 200
    assert upd.json()["preferred_language"] == lang_code

    # Re-login returns persisted language
    relogin = client.post("/api/auth/login", json={"email": email, "password": password})
    assert relogin.status_code == 200
    assert relogin.json()["user"]["preferred_language"] == lang_code


def test_scheduler_interval_is_five_minutes():
    settings = get_settings()
    assert settings.cleanup_interval_minutes == 5
    assert settings.retention_hours == 24


def test_expired_document_blocked_immediately_and_cleaned_completely_with_faiss(test_env, tmp_path):
    client = test_env["client"]
    db = test_env["db"]
    storage = test_env["storage"]
    user = register_and_login(client, email="expire24@example.com")

    up = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("lease.pdf", make_sample_pdf("Monthly rent 20000"), "application/pdf")},
    )
    assert up.status_code == 201
    doc_id = up.json()["document_id"]
    doc = db[collections.DOCUMENTS].find_one({"document_id": doc_id})
    assert doc["uploaded_at"] is not None
    assert doc["expires_at"] is not None

    # Index into a real FAISS store
    faiss_store = FAISSVectorStore(persist_dir=str(tmp_path), index_name="ret_test")
    embedder = _SimpleEmbedder()
    chunks = chunk_pages([PageContent(page=1, text="Monthly rent 20000")], document_id=doc_id, user_id=user["user"]["id"])
    faiss_store.upsert_chunks(
        document_id=doc_id,
        chunks=chunks,
        embeddings=embedder.embed_documents([c.text for c in chunks]),
        user_id=user["user"]["id"],
    )
    assert faiss_store.has_document(doc_id, user_id=user["user"]["id"]) is True

    # Simulate 24 hours + 1 minute passing (before scheduler runs!)
    past_time = utc_now() - timedelta(hours=24, minutes=1)
    db[collections.DOCUMENTS].update_one(
        {"document_id": doc_id},
        {"$set": {"expires_at": past_time, "upload_date": past_time - timedelta(hours=24)}},
    )

    # Backend API MUST immediately block access even before cleanup runs
    assert client.get(f"/api/documents/{doc_id}", headers=user["headers"]).status_code == 410
    assert client.get(f"/api/documents/{doc_id}/download", headers=user["headers"]).status_code == 410
    assert client.post(f"/api/analysis/{doc_id}/run", headers=user["headers"], json={"language": "en"}).status_code == 410
    assert (
        client.post(
            "/api/chat/multi-document",
            headers=user["headers"],
            json={"document_ids": [doc_id], "question": "What is rent?"},
        ).status_code
        == 410
    )

    # Run cleanup with simulated future timestamp and real FAISS deletion
    class _ProviderWithFaiss:
        def delete_vector_embeddings(self, target_doc_id: str):
            return faiss_store.delete_document_chunks(target_doc_id)

        def delete_third_party_files(self, target_doc_id: str, external_file_refs=None):
            return {"ok": True, "status": "no_external_files"}

    summary = run_retention_cleanup(
        db=db,
        storage=storage,
        ai_provider=_ProviderWithFaiss(),
        now=utc_now(),
    )
    assert summary["processed"] == 1
    assert summary["completed"] == 1

    # Verify all document-specific data is gone, while deletion_logs audit record remains
    assert db[collections.DOCUMENTS].find_one({"document_id": doc_id}) is None
    assert db[collections.EXTRACTED_TEXT].find_one({"document_id": doc_id}) is None
    assert db[collections.CONTRACT_ANALYSIS].find_one({"document_id": doc_id}) is None
    assert db[collections.CHAT_HISTORY].find_one({"document_id": doc_id}) is None
    assert storage.exists(doc["gridfs_file_id"]) is False
    assert faiss_store.has_document(doc_id) is False
    assert db[collections.DELETION_LOGS].find_one({"document_id": doc_id, "status": "completed"}) is not None


def test_full_analysis_cached_per_language_en_and_te(test_env):
    import json
    from types import SimpleNamespace
    from unittest.mock import MagicMock
    from app.ai.analysis.llm_client import GroqLLMClient
    from app.ai.rag import ChromaVectorStore
    from app.ai.services.ai_service import LandLordAIProvider
    from app.ai_integration.service import set_ai_provider
    from app.tests.test_ai_rag import _FakeChromaClient, _KeywordEmbedder

    client = test_env["client"]
    user = register_and_login(client, email="switch_lang@example.com")

    def _mock_complete(**kwargs):
        sys_msg = kwargs["messages"][0]["content"]
        if "'te'" in sys_msg:
            payload = {
                "summary_details": {"short_summary": "తెలుగు సారాంశం", "detailed_summary": "తెలుగు వివరణ", "contract_purpose": "అద్దె", "main_terms_and_conditions": [], "glossary": [], "source_pages": [1]},
                "parties": [{"name": "Alice", "role": "యజమాని", "responsibilities": "నిర్వహణ", "page": 1}],
                "important_dates": [{"label": "ప్రారంభ తేదీ", "date": "2027-01-01", "page": 1}],
                "payment_terms": [{"item": "నెలవారీ అద్దె", "amount": "INR 20,000", "frequency": "నెలవారీ", "page": 1}],
                "clauses": [{"category": "రద్దు", "title": "ముందస్తు రద్దు", "explanation": "30 రోజుల నోటీసు", "page": 1}],
                "obligations": [{"party": "అద్దెదారు", "obligation": "సమయానికి అద్దె చెల్లించాలి", "page": 1}],
                "potential_risks": [{"title": "ఆలస్య రుసుము", "label": "Needs Review", "description": "గరిష్ట పరిమితి లేదు", "page": 1}],
            }
        else:
            payload = {
                "summary_details": {"short_summary": "English summary", "detailed_summary": "English details", "contract_purpose": "Lease", "main_terms_and_conditions": [], "glossary": [], "source_pages": [1]},
                "parties": [{"name": "Alice", "role": "Landlord", "responsibilities": "Maintenance", "page": 1}],
                "important_dates": [{"label": "Start Date", "date": "2027-01-01", "page": 1}],
                "payment_terms": [{"item": "Monthly Rent", "amount": "INR 20,000", "frequency": "Monthly", "page": 1}],
                "clauses": [{"category": "Termination", "title": "Early Termination", "explanation": "30 days notice", "page": 1}],
                "obligations": [{"party": "Tenant", "obligation": "Pay rent on time", "page": 1}],
                "potential_risks": [{"title": "Late fee", "label": "Needs Review", "description": "No cap stated", "page": 1}],
            }
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))])

    sdk = MagicMock()
    sdk.chat.completions.create.side_effect = _mock_complete
    store = ChromaVectorStore(in_memory=True, client=_FakeChromaClient())
    store._collection = store._client.get_or_create_collection("lang_switch")
    set_ai_provider(LandLordAIProvider(llm_client=GroqLLMClient(api_key="dummy", sdk_client=sdk), embedder=_KeywordEmbedder(), vectorstore=store))

    up = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("lease.pdf", make_sample_pdf("Monthly rent INR 20,000"), "application/pdf")},
    )
    doc_id = up.json()["document_id"]

    # 1. Run in Telugu
    te_run = client.post(f"/api/analysis/{doc_id}/run", headers=user["headers"], json={"language": "te"})
    assert te_run.status_code == 200
    assert te_run.json()["selected_language"] == "te"
    assert te_run.json()["parties"][0]["role"] == "యజమాని"
    assert te_run.json()["clauses"][0]["title"] == "ముందస్తు రద్దు"

    # 2. Requesting English before English is generated reports selected_language='te' (not stale-labeled 'en')
    stale_check = client.get(f"/api/analysis/{doc_id}?lang=en", headers=user["headers"])
    assert stale_check.status_code == 200
    assert stale_check.json()["selected_language"] == "te"

    # 3. Run in English -> all sections in English
    en_run = client.post(f"/api/analysis/{doc_id}/run", headers=user["headers"], json={"language": "en"})
    assert en_run.status_code == 200
    assert en_run.json()["selected_language"] == "en"
    assert en_run.json()["parties"][0]["role"] == "Landlord"
    assert en_run.json()["clauses"][0]["title"] == "Early Termination"
    assert en_run.json()["potential_risks"][0]["description"] == "No cap stated"

    # 4. Both 'te' and 'en' are now independently cached
    assert client.get(f"/api/analysis/{doc_id}?lang=te", headers=user["headers"]).json()["parties"][0]["role"] == "యజమాని"
    assert client.get(f"/api/analysis/{doc_id}?lang=en", headers=user["headers"]).json()["parties"][0]["role"] == "Landlord"
