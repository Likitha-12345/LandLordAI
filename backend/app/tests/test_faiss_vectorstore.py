"""Unit & integration tests for the real FAISS vector store."""

from __future__ import annotations

import math
import os

import pytest

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from app.ai.rag import (
    ChromaVectorStore,
    FAISSVectorStore,
    VectorStoreError,
    chunk_pages,
    get_vectorstore,
)
from app.ai.rag.retrieval import index_universal_chunks, retrieve_across_documents
from app.ai.schemas.analysis_schema import PageContent


class _SimpleEmbedder:
    _VOCAB = ("rent", "deposit", "notice", "terminate", "penalty", "parking", "confidential", "secret")

    def _one(self, text: str) -> list[float]:
        low = text.lower()
        vec = [float(low.count(w)) + 0.01 for w in self._VOCAB]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._one(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._one(text)


def test_faiss_cosine_ranking_isolation_and_delete():
    embedder = _SimpleEmbedder()
    store = FAISSVectorStore(in_memory=True)

    c1 = chunk_pages(
        [
            PageContent(page=1, text="Monthly rent is ₹20,000 and deposit is ₹60,000."),
            PageContent(page=2, text="Early terminate requires two months notice and a penalty."),
        ],
        document_id="DOC-F1",
        user_id="USR-1",
    )
    c2 = chunk_pages(
        [PageContent(page=1, text="Confidential secret pricing schedule.")],
        document_id="DOC-F2",
        user_id="USR-2",
    )

    assert store.upsert_chunks(
        document_id="DOC-F1",
        chunks=c1,
        embeddings=embedder.embed_documents([c.text for c in c1]),
        user_id="USR-1",
    ) == 2
    assert store.upsert_chunks(
        document_id="DOC-F2",
        chunks=c2,
        embeddings=embedder.embed_documents([c.text for c in c2]),
        user_id="USR-2",
    ) == 1

    # Owner gets page 2 ranked first for termination/notice/penalty query
    hits = store.query_chunks(
        document_id="DOC-F1",
        query_embedding=embedder.embed_query("terminate notice penalty"),
        user_id="USR-1",
        top_k=2,
    )
    assert len(hits) == 2
    assert hits[0].page == 2
    assert hits[0].score is not None and hits[0].score > hits[1].score

    # Cross-user access MUST return zero hits
    blocked = store.query_chunks(
        document_id="DOC-F2",
        query_embedding=embedder.embed_query("confidential secret"),
        user_id="USR-1",
        top_k=3,
    )
    assert blocked == []

    # Delete removes DOC-F1 cleanly while preserving DOC-F2
    del_res = store.delete_document_chunks("DOC-F1")
    assert del_res["ok"] is True
    assert del_res["deleted_count"] == 2
    assert store.has_document("DOC-F1") is False
    assert store.has_document("DOC-F2", user_id="USR-2") is True


def test_faiss_persistence_and_multi_document_retrieval(tmp_path):
    embedder = _SimpleEmbedder()
    store1 = FAISSVectorStore(persist_dir=str(tmp_path), index_name="persist_test")

    index_universal_chunks(
        vectorstore=store1,
        embedder=embedder,
        document_id="DOC-A",
        units=[{"text": "Monthly rent is ₹20,000.", "page_number": 1, "section": "Rent"}],
        filename="lease_a.pdf",
        file_type="pdf",
        user_id="USR-OWNER",
    )
    index_universal_chunks(
        vectorstore=store1,
        embedder=embedder,
        document_id="DOC-B",
        units=[{"text": "Covered parking is included.", "sheet_name": "Amenities", "row_range": "1-3", "section": "Sheet Amenities"}],
        filename="addendum.xlsx",
        file_type="xlsx",
        user_id="USR-OWNER",
    )
    index_universal_chunks(
        vectorstore=store1,
        embedder=embedder,
        document_id="DOC-OTHER",
        units=[{"text": "Secret parking terms for another user.", "page_number": 1, "section": "Secret"}],
        filename="private.pdf",
        file_type="pdf",
        user_id="USR-STRANGER",
    )

    # Reload from disk into a fresh FAISSVectorStore instance
    store2 = FAISSVectorStore(persist_dir=str(tmp_path), index_name="persist_test")
    assert store2.has_document("DOC-A", user_id="USR-OWNER") is True
    assert store2.has_document("DOC-B", user_id="USR-OWNER") is True

    # Multi-document retrieval across DOC-A & DOC-B never leaks DOC-OTHER
    citations = retrieve_across_documents(
        vectorstore=store2,
        embedder=embedder,
        document_ids=["DOC-A", "DOC-B", "DOC-OTHER"],
        user_id="USR-OWNER",
        question="parking rent",
        top_k=5,
    )
    doc_ids = {c.document_id for c in citations}
    assert doc_ids == {"DOC-A", "DOC-B"}
    assert "DOC-OTHER" not in doc_ids

    # Delete all chunks and confirm index files cleaned up
    store2.delete_document_chunks("DOC-A")
    store2.delete_document_chunks("DOC-B")
    store2.delete_document_chunks("DOC-OTHER")
    assert not (tmp_path / "persist_test.faiss").exists()


def test_faiss_dimension_mismatch_and_factory():
    store = FAISSVectorStore(in_memory=True)
    store.upsert_raw(
        ids=["c1"],
        embeddings=[[1.0, 0.0, 0.0]],
        documents=["hello"],
        metadatas=[{"document_id": "D1", "user_id": "U1", "page": 1}],
    )
    with pytest.raises(VectorStoreError, match="dimension mismatch"):
        store.upsert_raw(
            ids=["c2"],
            embeddings=[[1.0, 0.0]],
            documents=["bad"],
            metadatas=[{"document_id": "D1", "user_id": "U1", "page": 1}],
        )

    assert isinstance(get_vectorstore("faiss"), FAISSVectorStore)
    assert isinstance(get_vectorstore("chroma"), ChromaVectorStore)
