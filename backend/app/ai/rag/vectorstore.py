"""ChromaDB vector store with strict document_id and user_id isolation."""

from __future__ import annotations

import logging
import os
import threading
from typing import Any, Dict, List, Optional

from app.ai.schemas.analysis_schema import DocumentChunk, RetrievedChunk

logger = logging.getLogger(__name__)

DEFAULT_COLLECTION_NAME = "landlordai_contracts"
DEFAULT_PERSIST_DIR = "./chroma_db"


class VectorStoreError(RuntimeError):
    """Raised on ChromaDB connection, indexing, query, or deletion errors."""


class ChromaVectorStore:
    """Thread-safe wrapper around ChromaDB enforcing per-document and per-user isolation."""

    def __init__(
        self,
        *,
        collection_name: Optional[str] = None,
        persist_dir: Optional[str] = None,
        chroma_host: Optional[str] = None,
        chroma_port: Optional[int] = None,
        in_memory: bool = False,
        client: Optional[Any] = None,
    ) -> None:
        self.collection_name = (
            collection_name or os.getenv("CHROMA_COLLECTION", DEFAULT_COLLECTION_NAME)
        ).strip() or DEFAULT_COLLECTION_NAME
        self.persist_dir = (
            persist_dir or os.getenv("CHROMA_PERSIST_DIR", DEFAULT_PERSIST_DIR)
        ).strip() or DEFAULT_PERSIST_DIR
        self.chroma_host = (
            chroma_host if chroma_host is not None else os.getenv("CHROMA_HOST", "")
        ).strip()
        raw_port = chroma_port if chroma_port is not None else os.getenv("CHROMA_PORT", "8000")
        try:
            self.chroma_port = int(raw_port)
        except (TypeError, ValueError):
            self.chroma_port = 8000
        self.in_memory = in_memory
        self._client = client
        self._collection = None
        self._lock = threading.Lock()

    def _get_collection(self) -> Any:
        if self._collection is not None:
            return self._collection
        with self._lock:
            if self._collection is not None:
                return self._collection
            try:
                import chromadb
            except ImportError as exc:
                raise VectorStoreError(
                    "chromadb is not installed. Install it with: pip install chromadb"
                ) from exc

            try:
                if self._client is None:
                    if self.in_memory:
                        self._client = chromadb.EphemeralClient()
                    elif self.chroma_host:
                        ssl_enabled = os.getenv("CHROMA_SSL", "false").lower() == "true"
                        self._client = chromadb.HttpClient(
                            host=self.chroma_host,
                            port=self.chroma_port,
                            ssl=ssl_enabled,
                        )
                    else:
                        self._client = chromadb.PersistentClient(path=self.persist_dir)

                self._collection = self._client.get_or_create_collection(
                    name=self.collection_name,
                    metadata={"hnsw:space": "cosine"},
                )
            except Exception as exc:
                logger.error("Failed to connect to ChromaDB (%s).", type(exc).__name__)
                raise VectorStoreError("Unable to connect to vector database (ChromaDB).") from exc

        return self._collection

    def upsert_chunks(
        self,
        *,
        document_id: str,
        chunks: List[DocumentChunk],
        embeddings: List[List[float]],
        user_id: str = "",
        replace_existing: bool = True,
    ) -> int:
        """Store chunk embeddings for a document, strictly tagged with doc/user ownership."""
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            raise VectorStoreError("document_id is required for indexing.")
        if len(chunks) != len(embeddings):
            raise VectorStoreError("Mismatch between number of chunks and embeddings.")

        collection = self._get_collection()
        clean_user_id = (user_id or "").strip()

        if replace_existing:
            self.delete_document_chunks(clean_doc_id)

        if not chunks:
            return 0

        ids = [c.chunk_id for c in chunks]
        documents = [c.text for c in chunks]
        metadatas: List[Dict[str, Any]] = [
            {
                "document_id": clean_doc_id,
                "user_id": c.user_id or clean_user_id,
                "page": int(c.page),
                "chunk_index": int(c.chunk_index),
                "clause_hint": (c.clause_hint or "")[:180],
            }
            for c in chunks
        ]

        try:
            collection.upsert(
                ids=ids,
                embeddings=embeddings,
                documents=documents,
                metadatas=metadatas,
            )
        except Exception as exc:
            logger.error("Failed to store chunks in ChromaDB for %s (%s).", clean_doc_id, type(exc).__name__)
            raise VectorStoreError("Failed to index contract chunks in vector database.") from exc

        logger.info("Indexed %d chunks for document %s.", len(chunks), clean_doc_id)
        return len(chunks)

    def query_chunks(
        self,
        *,
        document_id: str,
        query_embedding: List[float],
        user_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[RetrievedChunk]:
        """Retrieve top-k chunks strictly belonging to `document_id` (and `user_id` when given)."""
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            raise VectorStoreError("document_id is required for vector retrieval.")

        clean_user_id = (user_id or "").strip() if user_id is not None else ""
        if clean_user_id:
            where_filter: Dict[str, Any] = {
                "$and": [
                    {"document_id": {"$eq": clean_doc_id}},
                    {"user_id": {"$eq": clean_user_id}},
                ]
            }
        else:
            where_filter = {"document_id": {"$eq": clean_doc_id}}

        collection = self._get_collection()
        try:
            result = collection.query(
                query_embeddings=[query_embedding],
                n_results=max(1, top_k),
                where=where_filter,
                include=["documents", "metadatas", "distances"],
            )
        except Exception as exc:
            logger.error("ChromaDB query failed for %s (%s).", clean_doc_id, type(exc).__name__)
            raise VectorStoreError("Failed to search vector database (ChromaDB).") from exc

        ids_batch = (result.get("ids") or [[]])[0]
        docs_batch = (result.get("documents") or [[]])[0]
        metas_batch = (result.get("metadatas") or [[]])[0]
        dists_batch = (result.get("distances") or [[]])[0]

        retrieved: List[RetrievedChunk] = []
        for idx, chunk_id in enumerate(ids_batch):
            meta = metas_batch[idx] if idx < len(metas_batch) and metas_batch[idx] else {}
            text = docs_batch[idx] if idx < len(docs_batch) else ""
            # Defense-in-depth: never leak a chunk if metadata does not match exactly
            if meta.get("document_id") != clean_doc_id:
                continue
            if clean_user_id and meta.get("user_id") != clean_user_id:
                continue

            distance = dists_batch[idx] if idx < len(dists_batch) else None
            similarity = round(max(0.0, 1.0 - float(distance)), 4) if distance is not None else None
            retrieved.append(
                RetrievedChunk(
                    chunk_id=str(chunk_id),
                    document_id=clean_doc_id,
                    page=max(1, int(meta.get("page") or 1)),
                    text=str(text or ""),
                    clause_hint=str(meta.get("clause_hint") or ""),
                    score=similarity,
                )
            )
        return retrieved

    def has_document(self, document_id: str, *, user_id: Optional[str] = None) -> bool:
        """Return True if at least one chunk is indexed for the given document."""
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            return False
        clean_user_id = (user_id or "").strip() if user_id is not None else ""
        if clean_user_id:
            where_filter: Dict[str, Any] = {
                "$and": [
                    {"document_id": {"$eq": clean_doc_id}},
                    {"user_id": {"$eq": clean_user_id}},
                ]
            }
        else:
            where_filter = {"document_id": {"$eq": clean_doc_id}}

        collection = self._get_collection()
        try:
            res = collection.get(where=where_filter, limit=1, include=[])
            return bool(res.get("ids"))
        except Exception as exc:
            logger.error("ChromaDB lookup failed for %s (%s).", clean_doc_id, type(exc).__name__)
            raise VectorStoreError("Failed to inspect vector database (ChromaDB).") from exc

    def delete_document_chunks(self, document_id: str) -> Dict[str, Any]:
        """Delete all vector chunks associated with `document_id`."""
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            return {"ok": False, "status": "error", "detail": "document_id is required."}

        try:
            collection = self._get_collection()
            collection.delete(where={"document_id": {"$eq": clean_doc_id}})
            logger.info("Deleted vector chunks for document %s.", clean_doc_id)
            return {"ok": True, "status": "deleted", "document_id": clean_doc_id}
        except Exception as exc:
            logger.error("ChromaDB delete failed for %s (%s).", clean_doc_id, type(exc).__name__)
            return {
                "ok": False,
                "status": "error",
                "detail": f"ChromaDB deletion failed ({type(exc).__name__}).",
            }


def get_vectorstore(provider: Optional[str] = None) -> Any:
    """Return the configured vector store (defaults to FAISS; supports ChromaDB via env)."""
    chosen = (provider or os.getenv("VECTOR_STORE_PROVIDER", "faiss")).strip().lower()
    if chosen in ("chroma", "chromadb"):
        return ChromaVectorStore()
    from app.ai.rag.faiss_store import FAISSVectorStore

    return FAISSVectorStore()
