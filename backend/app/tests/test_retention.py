"""Tests for 24-hour expiration detection, full deletion pipeline, retry, and log safety."""

from __future__ import annotations

from datetime import timedelta

from app.database import collections
from app.models.document_models import utc_now
from app.retention.cleanup import run_retention_cleanup
from app.tests.conftest import make_sample_pdf, register_and_login


def test_expired_document_deleted_and_active_preserved(test_env):
    client = test_env["client"]
    db = test_env["db"]
    storage = test_env["storage"]
    ai_provider = test_env["ai_provider"]
    user = register_and_login(client, email="ret@example.com")

    # Upload expired document and run analysis + chat
    up_old = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("old_lease.pdf", make_sample_pdf("TOP_SECRET_TEXT"), "application/pdf")},
    )
    old_id = up_old.json()["document_id"]
    assert client.post(f"/api/analysis/{old_id}/run", headers=user["headers"]).status_code == 200
    assert (
        client.post(
            f"/api/chat/{old_id}",
            headers=user["headers"],
            json={"question": "What are the payment terms?"},
        ).status_code
        == 200
    )

    old_meta = db[collections.DOCUMENTS].find_one({"document_id": old_id})
    old_gridfs_id = old_meta["gridfs_file_id"]

    # Force expiry into the past (> 24h old)
    db[collections.DOCUMENTS].update_one(
        {"document_id": old_id},
        {"$set": {"expires_at": utc_now() - timedelta(minutes=5)}},
    )

    # Upload a fresh, non-expired document
    up_new = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("fresh_lease.pdf", make_sample_pdf(), "application/pdf")},
    )
    new_id = up_new.json()["document_id"]

    # Execute retention sweep
    summary = run_retention_cleanup(db=db, storage=storage, ai_provider=ai_provider)
    assert summary["processed"] == 1
    assert summary["completed"] == 1

    # All artifacts for expired document must be gone
    assert not storage.exists(old_gridfs_id)
    assert db[collections.EXTRACTED_TEXT].find_one({"document_id": old_id}) is None
    assert db[collections.CONTRACT_ANALYSIS].find_one({"document_id": old_id}) is None
    assert db[collections.CHAT_HISTORY].count_documents({"document_id": old_id}) == 0
    assert db[collections.DOCUMENTS].find_one({"document_id": old_id}) is None
    assert old_id in ai_provider.deleted_vectors
    assert old_id in ai_provider.deleted_third_party

    # Deletion log must remain and contain NO sensitive contract content
    log = db[collections.DELETION_LOGS].find_one({"document_id": old_id})
    assert log is not None
    assert log["status"] == "completed"
    assert "TOP_SECRET_TEXT" not in str(log)

    # Fresh document must be untouched
    assert db[collections.DOCUMENTS].find_one({"document_id": new_id}) is not None


def test_cleanup_partial_failure_and_retry_succeeds(test_env):
    client = test_env["client"]
    db = test_env["db"]
    storage = test_env["storage"]
    ai_provider = test_env["ai_provider"]
    user = register_and_login(client, email="retry@example.com")

    up = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("retry_doc.pdf", make_sample_pdf(), "application/pdf")},
    )
    doc_id = up.json()["document_id"]
    client.post(f"/api/analysis/{doc_id}/run", headers=user["headers"])

    db[collections.DOCUMENTS].update_one(
        {"document_id": doc_id},
        {"$set": {"expires_at": utc_now() - timedelta(hours=1)}},
    )

    # Simulate transient ChromaDB & GridFS failures on first sweep
    storage.fail_next_delete = True
    ai_provider.fail_vector_delete = True

    first = run_retention_cleanup(db=db, storage=storage, ai_provider=ai_provider)
    assert first["processed"] == 1
    assert first["failed"] == 1

    # Metadata must remain minimally present (status=deletion_pending) for retry
    pending = db[collections.DOCUMENTS].find_one({"document_id": doc_id})
    assert pending is not None
    assert pending["status"] == "deletion_pending"

    # Log records partial_failure with a scheduled next_retry_at
    fail_log = db[collections.DELETION_LOGS].find_one({"document_id": doc_id})
    assert fail_log["status"] == "partial_failure"
    assert fail_log["next_retry_at"] is not None

    # User cannot access document while deletion is pending
    assert client.get(f"/api/documents/{doc_id}", headers=user["headers"]).status_code == 404

    # Resolve transient outages and advance clock past next_retry_at
    ai_provider.fail_vector_delete = False
    retry_time = fail_log["next_retry_at"] + timedelta(minutes=1)
    second = run_retention_cleanup(
        db=db,
        storage=storage,
        ai_provider=ai_provider,
        now=retry_time,
    )
    assert second["processed"] == 1
    assert second["completed"] == 1

    # Now all data is completely purged, while deletion logs remain for audit
    assert db[collections.DOCUMENTS].find_one({"document_id": doc_id}) is None
    assert doc_id in ai_provider.deleted_vectors
    logs = list(db[collections.DELETION_LOGS].find({"document_id": doc_id}))
    assert len(logs) == 2
    assert any(l["status"] == "completed" for l in logs)
