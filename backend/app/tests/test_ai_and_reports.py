"""Tests for AI integration routes (analysis, chat, compare), reports, and health."""

from __future__ import annotations

from app.ai_integration.routes import get_decrypted_extracted_text
from app.database import collections
from app.tests.conftest import make_sample_pdf, register_and_login


def test_analysis_chat_and_reports_flow(test_env):
    client = test_env["client"]
    db = test_env["db"]
    user = register_and_login(client, email="ai@example.com")

    up = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("lease.pdf", make_sample_pdf("Sample text"), "application/pdf")},
    )
    doc_id = up.json()["document_id"]

    # Run analysis
    run_resp = client.post(
        f"/api/analysis/{doc_id}/run",
        headers=user["headers"],
        json={"language": "en"},
    )
    assert run_resp.status_code == 200, run_resp.text
    analysis = run_resp.json()
    for field in (
        "summary",
        "parties",
        "important_dates",
        "obligations",
        "payment_terms",
        "clauses",
        "confidentiality_conditions",
        "termination_conditions",
        "potential_risks",
        "source_references",
    ):
        assert field in analysis

    # Extracted text must be encrypted at rest in MongoDB
    ext_doc = db[collections.EXTRACTED_TEXT].find_one({"document_id": doc_id})
    assert b"Sample agreement text" not in ext_doc["encrypted_text"]
    decrypted = get_decrypted_extracted_text(db, doc_id, user["user"]["id"])
    assert "Sample agreement text" in decrypted

    # Retrieve saved analysis
    get_resp = client.get(f"/api/analysis/{doc_id}", headers=user["headers"])
    assert get_resp.status_code == 200
    assert get_resp.json()["status"] == "completed"

    # Chat & history
    chat_resp = client.post(
        f"/api/chat/{doc_id}",
        headers=user["headers"],
        json={"question": "What is the termination notice?", "language": "en"},
    )
    assert chat_resp.status_code == 200
    assert "Grounded answer" in chat_resp.json()["answer"]

    hist = client.get(f"/api/chat/{doc_id}/history", headers=user["headers"])
    assert hist.status_code == 200
    assert len(hist.json()) == 1

    # Reports: PDF, TXT, JSON
    pdf_rep = client.get(f"/api/reports/{doc_id}?format=pdf", headers=user["headers"])
    assert pdf_rep.status_code == 200
    assert pdf_rep.headers["content-type"].startswith("application/pdf")
    assert pdf_rep.content.startswith(b"%PDF-")

    txt_rep = client.get(f"/api/reports/{doc_id}?format=txt", headers=user["headers"])
    assert txt_rep.status_code == 200
    assert b"Disclaimer:" in txt_rep.content

    json_rep = client.get(f"/api/reports/{doc_id}?format=json", headers=user["headers"])
    assert json_rep.status_code == 200
    assert json_rep.json()["document_id"] == doc_id


def test_compare_contracts_and_health(test_env):
    client = test_env["client"]
    user = register_and_login(client, email="cmp@example.com")

    resp = client.post(
        "/api/compare",
        headers=user["headers"],
        files=[
            ("file1", ("v1.pdf", make_sample_pdf("Original"), "application/pdf")),
            ("file2", ("v2.pdf", make_sample_pdf("Revised"), "application/pdf")),
        ],
    )
    assert resp.status_code == 200, resp.text
    assert resp.json()["summary"]["total_changes"] == 1

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["status"] == "healthy"
    assert health.json()["database"] == "connected"

    policy = client.get("/api/retention/policy")
    assert policy.status_code == 200
    assert policy.json()["application_retention_hours"] == 24
