"""Unit tests for chunking, ChromaDB vector isolation, page citations, and RAG chatbot."""

from __future__ import annotations

import json
import math
from types import SimpleNamespace
from unittest.mock import MagicMock

from app.ai.analysis.llm_client import GroqLLMClient
from app.ai.rag import ChromaVectorStore, ContractRAGChatbot, chunk_pages
from app.ai.schemas.analysis_schema import PageContent


class _KeywordEmbedder:
    """Deterministic lightweight embedder for fast offline RAG tests."""

    _VOCAB = ("terminate", "early", "notice", "penalty", "rent", "deposit", "confidential", "secret")

    def _encode_one(self, text: str) -> list[float]:
        lower = text.lower()
        vec = [float(lower.count(word)) for word in self._VOCAB]
        norm = math.sqrt(sum(v * v for v in vec)) or 1.0
        return [v / norm for v in vec]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._encode_one(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._encode_one(text)


class _InMemoryChromaCollection:
    """Minimal Chroma-compatible in-memory double when chromadb isn't installed."""

    def __init__(self) -> None:
        self.rows: dict[str, dict] = {}

    @staticmethod
    def _matches(meta: dict, where: dict | None) -> bool:
        if not where:
            return True
        if "$and" in where:
            return all(_InMemoryChromaCollection._matches(meta, cond) for cond in where["$and"])
        for key, expr in where.items():
            expected = expr["$eq"] if isinstance(expr, dict) and "$eq" in expr else expr
            if meta.get(key) != expected:
                return False
        return True

    def upsert(self, ids, embeddings, documents, metadatas):
        for i, cid in enumerate(ids):
            self.rows[cid] = {
                "embedding": embeddings[i],
                "document": documents[i],
                "metadata": metadatas[i],
            }

    def query(self, query_embeddings, n_results, where=None, include=None):
        q = query_embeddings[0]
        scored = []
        for cid, row in self.rows.items():
            if not self._matches(row["metadata"], where):
                continue
            emb = row["embedding"]
            dot = sum(a * b for a, b in zip(q, emb))
            dist = 1.0 - dot
            scored.append((dist, cid, row))
        scored.sort(key=lambda item: item[0])
        top = scored[:n_results]
        return {
            "ids": [[x[1] for x in top]],
            "documents": [[x[2]["document"] for x in top]],
            "metadatas": [[x[2]["metadata"] for x in top]],
            "distances": [[x[0] for x in top]],
        }

    def get(self, where=None, limit=None, include=None):
        ids = [cid for cid, row in self.rows.items() if self._matches(row["metadata"], where)]
        if limit is not None:
            ids = ids[:limit]
        return {"ids": ids}

    def delete(self, where=None):
        to_delete = [cid for cid, row in self.rows.items() if self._matches(row["metadata"], where)]
        for cid in to_delete:
            del self.rows[cid]


class _FakeChromaClient:
    def __init__(self) -> None:
        self._col = _InMemoryChromaCollection()

    def get_or_create_collection(self, name, metadata=None):
        return self._col


def _mock_groq_json(payload: dict) -> GroqLLMClient:
    sdk = MagicMock()
    sdk.chat.completions.create.return_value = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )
    return GroqLLMClient(api_key="dummy", sdk_client=sdk)


def test_chunk_pages_preserves_doc_user_page_and_clause_hint():
    pages = [
        PageContent(page=1, text="Section 1: Payment\nMonthly rent is $2000 due on day 1."),
        PageContent(page=3, text="Section 4: Termination\nEarly exit requires 60 days notice."),
    ]
    chunks = chunk_pages(pages, document_id="DOC-1", user_id="USR-A", chunk_size=200, chunk_overlap=20)
    assert len(chunks) == 2
    assert chunks[0].document_id == "DOC-1"
    assert chunks[0].user_id == "USR-A"
    assert chunks[0].page == 1
    assert "Payment" in chunks[0].clause_hint
    assert chunks[1].page == 3
    assert "Termination" in chunks[1].clause_hint


def test_rag_retrieval_page_citation_and_cross_user_isolation():
    embedder = _KeywordEmbedder()
    store = ChromaVectorStore(in_memory=True, client=_FakeChromaClient())
    # Pre-bind collection without requiring chromadb import in environments lacking it
    store._collection = store._client.get_or_create_collection("test")

    doc1_pages = [
        PageContent(page=1, text="Section 1: Payment\nMonthly rent is $2,000."),
        PageContent(
            page=2,
            text="Section 4: Termination\nIf the tenant terminates early, 60 days notice and a $4,000 penalty apply.",
        ),
    ]
    doc2_pages = [
        PageContent(
            page=1,
            text="Section 2: Confidential\nAll secret pricing terms must stay confidential.",
        )
    ]

    c1 = chunk_pages(doc1_pages, document_id="DOC-USER1", user_id="USR-1")
    c2 = chunk_pages(doc2_pages, document_id="DOC-USER2", user_id="USR-2")
    store.upsert_chunks(
        document_id="DOC-USER1",
        chunks=c1,
        embeddings=embedder.embed_documents([c.text for c in c1]),
        user_id="USR-1",
    )
    store.upsert_chunks(
        document_id="DOC-USER2",
        chunks=c2,
        embeddings=embedder.embed_documents([c.text for c in c2]),
        user_id="USR-2",
    )

    llm = _mock_groq_json(
        {
            "answer": "If the tenant terminates early, 60 days notice and a $4,000 penalty apply (Page 2).",
            "cited_pages": [2],
            "clause_references": ["Section 4: Termination"],
            "not_found_in_document": False,
        }
    )
    bot = ContractRAGChatbot(vectorstore=store, embedder=embedder, llm_client=llm)

    # Valid owner query retrieves page 2 with citation
    ans = bot.answer_question(
        document_id="DOC-USER1",
        user_id="USR-1",
        question="What happens if the tenant terminates early penalty notice?",
    )
    assert ans.not_found_in_document is False
    assert 2 in ans.cited_pages
    assert "Page 2" in ans.source
    assert all(chunk["chunk_id"].startswith("DOC-USER1") for chunk in ans.rag_chunks)

    # Cross-user access attempt MUST return zero chunks and NOT call Groq
    cross_llm = _mock_groq_json({"answer": "SHOULD NOT BE CALLED"})
    cross_bot = ContractRAGChatbot(vectorstore=store, embedder=embedder, llm_client=cross_llm)
    blocked = cross_bot.answer_question(
        document_id="DOC-USER2",
        user_id="USR-1",
        question="What are the confidential secret pricing terms?",
    )
    assert blocked.not_found_in_document is True
    assert blocked.rag_chunks == []
    cross_llm._sdk_client.chat.completions.create.assert_not_called()

    # Deletion hook removes chunks cleanly
    del_res = store.delete_document_chunks("DOC-USER1")
    assert del_res["ok"] is True
    assert store.has_document("DOC-USER1") is False
    assert store.has_document("DOC-USER2") is True


def test_real_chromadb_ephemeral_isolation_and_delete():
    import pytest

    pytest.importorskip("chromadb")

    embedder = _KeywordEmbedder()
    store = ChromaVectorStore(
        collection_name="test_landlordai_ephemeral",
        in_memory=True,
    )

    c1 = chunk_pages(
        [PageContent(page=1, text="Monthly rent is $2,500 due on the 1st. Early termination penalty applies.")],
        document_id="DOC-REAL-1",
        user_id="USR-REAL-A",
    )
    c2 = chunk_pages(
        [PageContent(page=1, text="Confidential secret vendor pricing terms.")],
        document_id="DOC-REAL-2",
        user_id="USR-REAL-B",
    )
    store.upsert_chunks(
        document_id="DOC-REAL-1",
        chunks=c1,
        embeddings=embedder.embed_documents([c.text for c in c1]),
        user_id="USR-REAL-A",
    )
    store.upsert_chunks(
        document_id="DOC-REAL-2",
        chunks=c2,
        embeddings=embedder.embed_documents([c.text for c in c2]),
        user_id="USR-REAL-B",
    )

    # Owner gets their chunk
    own_hits = store.query_chunks(
        document_id="DOC-REAL-1",
        query_embedding=embedder.embed_query("penalty rent"),
        user_id="USR-REAL-A",
        top_k=3,
    )
    assert len(own_hits) == 1
    assert own_hits[0].document_id == "DOC-REAL-1"
    assert own_hits[0].page == 1

    # Wrong user gets ZERO chunks from DOC-REAL-2
    blocked_hits = store.query_chunks(
        document_id="DOC-REAL-2",
        query_embedding=embedder.embed_query("confidential secret"),
        user_id="USR-REAL-A",
        top_k=3,
    )
    assert blocked_hits == []

    # Delete removes DOC-REAL-1 while preserving DOC-REAL-2
    assert store.delete_document_chunks("DOC-REAL-1")["ok"] is True
    assert store.has_document("DOC-REAL-1") is False
    assert store.has_document("DOC-REAL-2") is True
    store.delete_document_chunks("DOC-REAL-2")
