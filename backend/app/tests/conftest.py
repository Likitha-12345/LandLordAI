"""Shared PyTest fixtures using mongomock and an in-memory GridFS double."""

from __future__ import annotations

import base64
import io
import os
import secrets
import zipfile
from typing import Any, Dict, List, Optional
from uuid import uuid4

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
try:
    import faiss  # noqa: F401  # Load before chromadb/onnxruntime to avoid Windows OpenMP DLL conflict
except Exception:
    pass

import mongomock
import pytest
from bson import ObjectId
from fastapi.testclient import TestClient

# Configure deterministic test environment BEFORE importing app modules
TEST_JWT_SECRET = "test-jwt-secret-key-minimum-32-characters-long-123456"
TEST_ENC_KEY = base64.b64encode(secrets.token_bytes(32)).decode("ascii")

os.environ["APP_ENV"] = "testing"
os.environ["MONGODB_URI"] = "mongodb://localhost:27017"
os.environ["DATABASE_NAME"] = "contract_explainer_test"
os.environ["JWT_SECRET"] = TEST_JWT_SECRET
os.environ["JWT_ALGORITHM"] = "HS256"
os.environ["ACCESS_TOKEN_EXPIRE_MINUTES"] = "30"
os.environ["ENCRYPTION_KEY"] = TEST_ENC_KEY
os.environ["FRONTEND_URL"] = "http://localhost:5173"
os.environ["ENABLE_SCHEDULER"] = "false"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["MAX_UPLOAD_SIZE_MB"] = "1"
os.environ["RETENTION_HOURS"] = "24"
os.environ["CLEANUP_MAX_RETRIES"] = "3"

from app.ai_integration.service import AIProviderInterface, set_ai_provider
from app.config import get_settings
from app.database.collections import ensure_indexes
from app.database.mongodb import mongo_manager
from app.documents.storage import StorageNotFoundError, set_storage_factory
from app.main import create_app


class InMemoryGridFSStorage:
    """GridFS-compatible storage test double storing encrypted payloads in memory."""

    def __init__(self) -> None:
        self.files: Dict[str, Dict[str, Any]] = {}
        self.fail_next_delete: bool = False

    def upload_bytes(
        self,
        *,
        filename: str,
        data: bytes,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        file_id = str(ObjectId())
        self.files[file_id] = {
            "filename": filename,
            "data": data,
            "metadata": metadata or {},
        }
        return file_id

    def download_bytes(self, file_id: str) -> bytes:
        record = self.files.get(str(file_id))
        if not record:
            raise StorageNotFoundError(f"Stored file '{file_id}' was not found.")
        return record["data"]

    def exists(self, file_id: str) -> bool:
        return str(file_id) in self.files

    def delete_file(self, file_id: str) -> bool:
        if self.fail_next_delete:
            self.fail_next_delete = False
            raise RuntimeError("Simulated GridFS transient outage.")
        return self.files.pop(str(file_id), None) is not None


class RecordingAIProvider(AIProviderInterface):
    """Configurable test AI provider recording vector & third-party deletion calls."""

    provider_name = "test_ai_provider"

    def __init__(self) -> None:
        self.deleted_vectors: List[str] = []
        self.deleted_third_party: List[str] = []
        self.fail_vector_delete: bool = False
        self.fail_third_party_delete: bool = False

    def extract_text(
        self,
        *,
        document_id: str,
        file_bytes: bytes,
        mime_type: str,
        filename: str,
        ocr_enabled: bool = False,
    ) -> Dict[str, Any]:
        return {
            "text": f"Sample agreement text for {filename}. Confidential lease terms.",
            "pages": 2,
            "ocr_used": ocr_enabled,
        }

    def analyze_contract(
        self,
        *,
        document_id: str,
        text: str,
        filename: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        return {
            "summary": f"Summary of {filename} ({language}).",
            "parties": [{"name": "Alice Landlord", "role": "Landlord"}],
            "important_dates": [{"label": "Start", "date": "2027-01-01"}],
            "obligations": [{"party": "Tenant", "obligation": "Pay rent on time"}],
            "payment_terms": [{"item": "Rent", "amount": "$2000", "frequency": "Monthly"}],
            "clauses": [{"category": "Confidentiality", "title": "Privacy"}],
            "confidentiality_conditions": [{"detail": "Keep terms confidential"}],
            "termination_conditions": [{"detail": "30 days written notice"}],
            "potential_risks": [{"title": "Late fee cap missing", "label": "Needs Review"}],
            "source_references": [{"page": 1, "clause": "Section 1"}],
            "external_ai_file_refs": [f"groq-file-{uuid4().hex[:6]}"],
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
            "answer": f"Grounded answer to: {question}",
            "source": "Page 1 - Section 1",
            "rag_chunks": [{"page": 1, "text": "30 days written notice"}],
            "retrieval_mode": "RAG Test Double",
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
        return {
            "original_filename": file1_name,
            "revised_filename": file2_name,
            "compared_at": "2026-12-24T00:00:00+00:00",
            "provider": self.provider_name,
            "summary": {
                "total_changes": 1,
                "added": 0,
                "deleted": 0,
                "modified": 1,
                "overview": "One clause modified.",
            },
            "changes": [
                {
                    "id": "CHG-1",
                    "type": "modified",
                    "clause": "Section 2",
                    "explanation": "Notice period changed.",
                }
            ],
        }

    def delete_vector_embeddings(self, document_id: str) -> Dict[str, Any]:
        if self.fail_vector_delete:
            return {"ok": False, "status": "error", "detail": "ChromaDB timeout"}
        self.deleted_vectors.append(document_id)
        return {"ok": True, "status": "deleted"}

    def delete_third_party_files(
        self,
        document_id: str,
        external_file_refs: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        if self.fail_third_party_delete:
            return {"ok": False, "status": "error", "detail": "Provider delete 503"}
        self.deleted_third_party.append(document_id)
        return {"ok": True, "status": "deleted"}


def make_sample_pdf(body_text: str = "Residential Lease Agreement") -> bytes:
    """Create a minimal valid PDF byte payload."""
    content = (
        f"%PDF-1.4\n"
        f"1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj\n"
        f"2 0 obj << /Type /Pages /Kids [3 0 R] /Count 1 >> endobj\n"
        f"3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >> endobj\n"
        f"4 0 obj << /Length {len(body_text) + 30} >> stream\n"
        f"BT /F1 12 Tf 72 720 Td ({body_text}) Tj ET\n"
        f"endstream endobj\n"
        f"trailer << /Root 1 0 R >>\n%%EOF\n"
    )
    return content.encode("latin-1")


def make_sample_docx(text: str = "Service Agreement Terms") -> bytes:
    """Create a minimal valid DOCX ZIP archive in memory."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "[Content_Types].xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
            '<Default Extension="xml" ContentType="application/xml"/></Types>',
        )
        zf.writestr(
            "word/document.xml",
            '<?xml version="1.0" encoding="UTF-8"?>'
            '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
            f"<w:body><w:p><w:r><w:t>{text}</w:t></w:r></w:p></w:body></w:document>",
        )
    return buf.getvalue()


@pytest.fixture()
def test_env():
    get_settings.cache_clear()
    mock_client = mongomock.MongoClient(tz_aware=True)
    db = mock_client["contract_explainer_test"]
    ensure_indexes(db)
    storage = InMemoryGridFSStorage()
    ai_provider = RecordingAIProvider()

    mongo_manager.set_database_override(db, mock_client)
    set_storage_factory(lambda _db: storage)
    set_ai_provider(ai_provider)

    app = create_app()
    with TestClient(app) as client:
        yield {
            "client": client,
            "db": db,
            "storage": storage,
            "ai_provider": ai_provider,
            "app": app,
        }

    set_ai_provider(None)
    set_storage_factory(None)
    mongo_manager.close()
    get_settings.cache_clear()


def register_and_login(
    client: TestClient,
    *,
    name: str = "Test User",
    email: str = "user@example.com",
    password: str = "StrongPassword123!",
) -> Dict[str, Any]:
    reg = client.post(
        "/api/auth/register",
        json={"name": name, "email": email, "password": password},
    )
    assert reg.status_code == 201, reg.text

    login = client.post(
        "/api/auth/login",
        json={"email": email, "password": password},
    )
    assert login.status_code == 200, login.text
    data = login.json()
    return {
        "user": data["user"],
        "token": data["access_token"],
        "headers": {"Authorization": f"Bearer {data['access_token']}"},
    }
