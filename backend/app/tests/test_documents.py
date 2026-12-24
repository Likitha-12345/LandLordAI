"""Tests for encrypted GridFS upload, listing, download, delete, and ownership isolation."""

from __future__ import annotations

from app.database import collections
from app.tests.conftest import make_sample_docx, make_sample_pdf, register_and_login


def test_upload_encrypts_in_gridfs_and_downloads_plaintext(test_env):
    client = test_env["client"]
    db = test_env["db"]
    storage = test_env["storage"]
    user = register_and_login(client, email="owner@example.com")

    pdf_bytes = make_sample_pdf("Secret Tenant Rent Clause $2500")
    upload = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("lease.pdf", pdf_bytes, "application/pdf")},
        data={"user_id": "SPOOFED-USER-ID"},  # Must be ignored!
    )
    assert upload.status_code == 201, upload.text
    doc_id = upload.json()["document_id"]

    # Ownership must come from verified JWT, never client form data
    meta = db[collections.DOCUMENTS].find_one({"document_id": doc_id})
    assert meta["user_id"] == user["user"]["id"]
    assert meta["user_id"] != "SPOOFED-USER-ID"

    # Stored binary in GridFS must be encrypted (plaintext absent)
    raw_stored = storage.download_bytes(meta["gridfs_file_id"])
    assert raw_stored != pdf_bytes
    assert b"Secret Tenant Rent Clause" not in raw_stored

    # Download returns exact decrypted original bytes
    dl = client.get(f"/api/documents/{doc_id}/download", headers=user["headers"])
    assert dl.status_code == 200
    assert dl.content == pdf_bytes
    assert dl.headers["x-content-type-options"] == "nosniff"
    assert dl.headers["cache-control"] == "no-store"


def test_docx_upload_list_and_delete(test_env):
    client = test_env["client"]
    db = test_env["db"]
    storage = test_env["storage"]
    ai_provider = test_env["ai_provider"]
    user = register_and_login(client, email="docx@example.com")

    docx_bytes = make_sample_docx("Confidential advisory agreement")
    upload = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={
            "file": (
                "advisory.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert upload.status_code == 201
    doc_id = upload.json()["document_id"]
    meta = db[collections.DOCUMENTS].find_one({"document_id": doc_id})
    gridfs_id = meta["gridfs_file_id"]

    listing = client.get("/api/documents", headers=user["headers"])
    assert listing.status_code == 200
    assert any(item["document_id"] == doc_id for item in listing.json())
    assert "gridfs_file_id" not in listing.json()[0]

    delete_resp = client.delete(f"/api/documents/{doc_id}", headers=user["headers"])
    assert delete_resp.status_code == 200
    assert delete_resp.json()["deleted"] is True

    assert not storage.exists(gridfs_id)
    assert db[collections.DOCUMENTS].find_one({"document_id": doc_id}) is None
    assert doc_id in ai_provider.deleted_vectors
    # Deletion audit log must remain intact
    log = db[collections.DELETION_LOGS].find_one({"document_id": doc_id})
    assert log is not None
    assert log["status"] == "completed"


def test_cross_user_ownership_enforced(test_env):
    client = test_env["client"]
    alice = register_and_login(client, email="alice@example.com")
    bob = register_and_login(client, email="bob@example.com")

    upload = client.post(
        "/api/documents/upload",
        headers=alice["headers"],
        files={"file": ("alice_lease.pdf", make_sample_pdf(), "application/pdf")},
    )
    doc_id = upload.json()["document_id"]

    # Bob cannot list, read, download, analyze, chat, report, or delete Alice's document
    bob_list = client.get("/api/documents", headers=bob["headers"])
    assert bob_list.status_code == 200
    assert bob_list.json() == []

    assert client.get(f"/api/documents/{doc_id}", headers=bob["headers"]).status_code == 403
    assert client.get(f"/api/documents/{doc_id}/download", headers=bob["headers"]).status_code == 403
    assert client.delete(f"/api/documents/{doc_id}", headers=bob["headers"]).status_code == 403
    assert client.post(f"/api/analysis/{doc_id}/run", headers=bob["headers"]).status_code == 403
    assert client.get(f"/api/analysis/{doc_id}", headers=bob["headers"]).status_code == 403
    assert (
        client.post(f"/api/chat/{doc_id}", headers=bob["headers"], json={"question": "Who?"}).status_code
        == 403
    )
    assert client.get(f"/api/reports/{doc_id}", headers=bob["headers"]).status_code == 403


def test_reject_invalid_upload_signature(test_env):
    client = test_env["client"]
    user = register_and_login(client, email="val@example.com")

    resp = client.post(
        "/api/documents/upload",
        headers=user["headers"],
        files={"file": ("spoof.pdf", b"not actually a pdf", "application/pdf")},
    )
    assert resp.status_code == 400
