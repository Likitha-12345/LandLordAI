"""Thread-safe, persistent FAISS vector store with strict document_id and user_id isolation.

Uses `faiss.IndexFlatIP` over L2-normalized float32 embeddings so inner product equals
exact cosine similarity. Supports both the high-level `upsert_chunks`/`query_chunks` API
and a lightweight `.upsert`/`.query`/`.get`/`.delete` collection adapter so universal
multi-document RAG (`retrieval.py`) runs seamlessly on FAISS without duplicating code.
"""

from __future__ import annotations

import json
import logging
import os
import threading
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np

from app.ai.schemas.analysis_schema import DocumentChunk, RetrievedChunk

logger = logging.getLogger(__name__)

DEFAULT_FAISS_DIR = "./faiss_index"
DEFAULT_INDEX_NAME = "landlordai_contracts"


def _matches_where(meta: Dict[str, Any], where: Optional[Dict[str, Any]]) -> bool:
    """Evaluate Chroma-style metadata filters strictly against a chunk's metadata."""
    if not where:
        return True
    if "$and" in where:
        return all(_matches_where(meta, cond) for cond in where["$and"])
    if "$or" in where:
        return any(_matches_where(meta, cond) for cond in where["$or"])

    for key, expr in where.items():
        actual = meta.get(key)
        if isinstance(expr, dict):
            if "$eq" in expr and actual != expr["$eq"]:
                return False
            if "$ne" in expr and actual == expr["$ne"]:
                return False
            if "$in" in expr and actual not in expr["$in"]:
                return False
        elif actual != expr:
            return False
    return True


def _normalize_matrix(vectors: List[List[float]]) -> np.ndarray:
    """Convert embedding list to L2-normalized float32 matrix (N, D)."""
    arr = np.asarray(vectors, dtype=np.float32)
    if arr.ndim == 1:
        arr = arr.reshape(1, -1)
    norms = np.linalg.norm(arr, axis=1, keepdims=True)
    norms = np.where(norms == 0.0, 1.0, norms)
    return arr / norms


class _FAISSCollectionAdapter:
    """Adapter exposing upsert/query/get/delete over a FAISSVectorStore for retrieval.py."""

    def __init__(self, store: "FAISSVectorStore") -> None:
        self._store = store

    def upsert(
        self,
        *,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> None:
        self._store.upsert_raw(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    def query(
        self,
        *,
        query_embeddings: List[List[float]],
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None,
        include: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        _ = include
        return self._store.query_raw(
            query_embedding=query_embeddings[0],
            n_results=n_results,
            where=where,
        )

    def get(
        self,
        *,
        where: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
        include: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        _ = include
        ids = self._store.get_ids(where=where, limit=limit)
        return {"ids": ids}

    def delete(self, *, where: Optional[Dict[str, Any]] = None) -> None:
        self._store.delete_where(where=where)


class FAISSVectorStore:
    """Persistent FAISS cosine-similarity vector store with per-user & per-document isolation."""

    def __init__(
        self,
        *,
        persist_dir: Optional[str] = None,
        index_name: Optional[str] = None,
        in_memory: bool = False,
    ) -> None:
        self.persist_dir = Path(
            (persist_dir or os.getenv("FAISS_INDEX_DIR", DEFAULT_FAISS_DIR)).strip()
            or DEFAULT_FAISS_DIR
        )
        self.index_name = (
            (index_name or os.getenv("FAISS_INDEX_NAME", DEFAULT_INDEX_NAME)).strip()
            or DEFAULT_INDEX_NAME
        )
        self.in_memory = in_memory
        self._lock = threading.RLock()
        self._index: Any = None
        self._dim: Optional[int] = None
        self._ids: List[str] = []
        self._documents: List[str] = []
        self._metadatas: List[Dict[str, Any]] = []
        self._adapter = _FAISSCollectionAdapter(self)
        self._loaded = False

    def _index_path(self) -> Path:
        return self.persist_dir / f"{self.index_name}.faiss"

    def _meta_path(self) -> Path:
        return self.persist_dir / f"{self.index_name}.meta.json"

    @staticmethod
    def _import_faiss() -> Any:
        # Guard against Windows OpenMP duplicate-runtime aborts when numpy/torch/chromadb are loaded
        os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")
        try:
            import faiss
        except ImportError as exc:
            from app.ai.rag.vectorstore import VectorStoreError

            raise VectorStoreError(
                "faiss-cpu is not installed. Install it with: pip install faiss-cpu"
            ) from exc
        return faiss

    def _ensure_loaded(self) -> None:
        if self._loaded:
            return
        with self._lock:
            if self._loaded:
                return
            self._loaded = True
            if self.in_memory:
                return
            idx_path = self._index_path()
            meta_path = self._meta_path()
            if not idx_path.exists() or not meta_path.exists():
                return
            try:
                faiss = self._import_faiss()
                loaded_index = faiss.read_index(str(idx_path))
                with open(meta_path, "r", encoding="utf-8") as fh:
                    meta = json.load(fh)
                ids = list(meta.get("ids") or [])
                docs = list(meta.get("documents") or [])
                metas = list(meta.get("metadatas") or [])
                if loaded_index.ntotal == len(ids) == len(docs) == len(metas):
                    self._index = loaded_index
                    self._dim = int(loaded_index.d)
                    self._ids = ids
                    self._documents = docs
                    self._metadatas = metas
                    logger.info("Loaded FAISS index '%s' (%d vectors).", self.index_name, loaded_index.ntotal)
                else:
                    logger.warning("FAISS index/metadata length mismatch; starting clean.")
            except Exception as exc:
                logger.warning("Failed to load persisted FAISS index (%s); starting clean.", type(exc).__name__)

    def _persist(self) -> None:
        if self.in_memory:
            return
        faiss = self._import_faiss()
        self.persist_dir.mkdir(parents=True, exist_ok=True)
        idx_path = self._index_path()
        meta_path = self._meta_path()

        if self._index is None or self._index.ntotal == 0:
            for p in (idx_path, meta_path):
                if p.exists():
                    try:
                        p.unlink()
                    except OSError:
                        pass
            return

        tmp_idx = idx_path.with_suffix(".faiss.tmp")
        tmp_meta = meta_path.with_suffix(".meta.json.tmp")
        faiss.write_index(self._index, str(tmp_idx))
        with open(tmp_meta, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "ids": self._ids,
                    "documents": self._documents,
                    "metadatas": self._metadatas,
                },
                fh,
                ensure_ascii=False,
            )
        os.replace(tmp_idx, idx_path)
        os.replace(tmp_meta, meta_path)

    def _get_collection(self) -> _FAISSCollectionAdapter:
        """Return adapter compatible with universal retrieval.py."""
        self._ensure_loaded()
        return self._adapter

    def _rebuild_excluding(self, exclude_positions: set[int]) -> None:
        """Rebuild the flat FAISS index without excluded vector positions."""
        if not exclude_positions:
            return
        faiss = self._import_faiss()
        keep = [i for i in range(len(self._ids)) if i not in exclude_positions]
        if not keep or self._index is None or self._dim is None:
            self._index = None
            self._dim = None
            self._ids = []
            self._documents = []
            self._metadatas = []
            return

        kept_vectors = np.vstack([self._index.reconstruct(i) for i in keep]).astype(np.float32)
        new_index = faiss.IndexFlatIP(self._dim)
        new_index.add(kept_vectors)
        self._index = new_index
        self._ids = [self._ids[i] for i in keep]
        self._documents = [self._documents[i] for i in keep]
        self._metadatas = [self._metadatas[i] for i in keep]

    def upsert_raw(
        self,
        *,
        ids: List[str],
        embeddings: List[List[float]],
        documents: List[str],
        metadatas: List[Dict[str, Any]],
    ) -> None:
        """Insert or replace vectors and metadata atomically."""
        from app.ai.rag.vectorstore import VectorStoreError

        if not (len(ids) == len(embeddings) == len(documents) == len(metadatas)):
            raise VectorStoreError("Mismatch between ids, embeddings, documents, and metadatas lengths.")
        if not ids:
            return

        matrix = _normalize_matrix(embeddings)
        dim = int(matrix.shape[1])
        faiss = self._import_faiss()

        with self._lock:
            self._ensure_loaded()

            if self._dim is not None and self._dim != dim:
                raise VectorStoreError(
                    f"Embedding dimension mismatch: expected {self._dim}, received {dim}."
                )

            # Remove existing rows matching incoming ids to emulate upsert semantics
            incoming = set(ids)
            existing_pos = {i for i, cid in enumerate(self._ids) if cid in incoming}
            if existing_pos:
                self._rebuild_excluding(existing_pos)

            if self._index is None:
                self._index = faiss.IndexFlatIP(dim)
                self._dim = dim

            self._index.add(matrix)
            self._ids.extend(str(cid) for cid in ids)
            self._documents.extend(str(doc or "") for doc in documents)
            self._metadatas.extend(dict(meta or {}) for meta in metadatas)
            self._persist()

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
        from app.ai.rag.vectorstore import VectorStoreError

        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            raise VectorStoreError("document_id is required for indexing.")
        if len(chunks) != len(embeddings):
            raise VectorStoreError("Mismatch between number of chunks and embeddings.")

        with self._lock:
            self._ensure_loaded()
            if replace_existing:
                self.delete_document_chunks(clean_doc_id)
            if not chunks:
                return 0

            clean_user_id = (user_id or "").strip()
            ids = [c.chunk_id for c in chunks]
            docs = [c.text for c in chunks]
            metas = [
                {
                    "document_id": clean_doc_id,
                    "user_id": c.user_id or clean_user_id,
                    "page": int(c.page),
                    "chunk_index": int(c.chunk_index),
                    "clause_hint": (c.clause_hint or "")[:180],
                }
                for c in chunks
            ]
            self.upsert_raw(ids=ids, embeddings=embeddings, documents=docs, metadatas=metas)

        logger.info("FAISS indexed %d chunks for document %s.", len(chunks), clean_doc_id)
        return len(chunks)

    def query_raw(
        self,
        *,
        query_embedding: List[float],
        n_results: int = 5,
        where: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Search exact cosine similarity over metadata-filtered subset (zero cross-user leakage)."""
        with self._lock:
            self._ensure_loaded()
            if self._index is None or self._index.ntotal == 0 or not self._ids:
                return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

            candidates = [i for i, meta in enumerate(self._metadatas) if _matches_where(meta, where)]
            if not candidates:
                return {"ids": [[]], "documents": [[]], "metadatas": [[]], "distances": [[]]}

            q_vec = _normalize_matrix([query_embedding])[0]
            # Exact dot product only on authorized candidate rows (fast & leak-free)
            scored: List[tuple[float, int]] = []
            for pos in candidates:
                vec = self._index.reconstruct(pos)
                sim = float(np.dot(q_vec, vec))
                scored.append((sim, pos))

            scored.sort(key=lambda item: item[0], reverse=True)
            top = scored[: max(1, n_results)]

            ids_out = [self._ids[pos] for _, pos in top]
            docs_out = [self._documents[pos] for _, pos in top]
            metas_out = [self._metadatas[pos] for _, pos in top]
            # Convert cosine similarity [-1, 1] to distance [0, 2] to match Chroma convention (dist = 1 - sim)
            dists_out = [max(0.0, 1.0 - sim) for sim, _ in top]
            return {
                "ids": [ids_out],
                "documents": [docs_out],
                "metadatas": [metas_out],
                "distances": [dists_out],
            }

    def query_chunks(
        self,
        *,
        document_id: str,
        query_embedding: List[float],
        user_id: Optional[str] = None,
        top_k: int = 5,
    ) -> List[RetrievedChunk]:
        """Retrieve top-k chunks strictly belonging to `document_id` (and `user_id` when given)."""
        from app.ai.rag.vectorstore import VectorStoreError

        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            raise VectorStoreError("document_id is required for vector retrieval.")

        clean_user_id = (user_id or "").strip() if user_id is not None else ""
        if clean_user_id:
            where: Dict[str, Any] = {
                "$and": [
                    {"document_id": {"$eq": clean_doc_id}},
                    {"user_id": {"$eq": clean_user_id}},
                ]
            }
        else:
            where = {"document_id": {"$eq": clean_doc_id}}

        raw = self.query_raw(query_embedding=query_embedding, n_results=top_k, where=where)
        ids_batch = raw["ids"][0]
        docs_batch = raw["documents"][0]
        metas_batch = raw["metadatas"][0]
        dists_batch = raw["distances"][0]

        results: List[RetrievedChunk] = []
        for idx, cid in enumerate(ids_batch):
            meta = metas_batch[idx]
            if meta.get("document_id") != clean_doc_id:
                continue
            if clean_user_id and meta.get("user_id") != clean_user_id:
                continue
            sim = round(max(0.0, 1.0 - float(dists_batch[idx])), 4)
            results.append(
                RetrievedChunk(
                    chunk_id=str(cid),
                    document_id=clean_doc_id,
                    page=max(1, int(meta.get("page") or 1)),
                    text=str(docs_batch[idx] or ""),
                    clause_hint=str(meta.get("clause_hint") or ""),
                    score=sim,
                )
            )
        return results

    def get_ids(
        self,
        *,
        where: Optional[Dict[str, Any]] = None,
        limit: Optional[int] = None,
    ) -> List[str]:
        with self._lock:
            self._ensure_loaded()
            matched = [cid for cid, meta in zip(self._ids, self._metadatas) if _matches_where(meta, where)]
            return matched[:limit] if limit is not None else matched

    def has_document(self, document_id: str, *, user_id: Optional[str] = None) -> bool:
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            return False
        clean_user_id = (user_id or "").strip() if user_id is not None else ""
        if clean_user_id:
            where: Dict[str, Any] = {
                "$and": [
                    {"document_id": {"$eq": clean_doc_id}},
                    {"user_id": {"$eq": clean_user_id}},
                ]
            }
        else:
            where = {"document_id": {"$eq": clean_doc_id}}
        return bool(self.get_ids(where=where, limit=1))

    def delete_where(self, *, where: Optional[Dict[str, Any]] = None) -> int:
        with self._lock:
            self._ensure_loaded()
            drop = {i for i, meta in enumerate(self._metadatas) if _matches_where(meta, where)}
            if not drop:
                return 0
            self._rebuild_excluding(drop)
            self._persist()
            return len(drop)

    def delete_document_chunks(self, document_id: str) -> Dict[str, Any]:
        """Delete all FAISS vectors associated with `document_id`."""
        clean_doc_id = (document_id or "").strip()
        if not clean_doc_id:
            return {"ok": False, "status": "error", "detail": "document_id is required."}
        try:
            removed = self.delete_where(where={"document_id": {"$eq": clean_doc_id}})
            logger.info("FAISS deleted %d vector chunks for document %s.", removed, clean_doc_id)
            return {
                "ok": True,
                "status": "deleted",
                "document_id": clean_doc_id,
                "deleted_count": removed,
            }
        except Exception as exc:
            logger.error("FAISS delete failed for %s (%s).", clean_doc_id, type(exc).__name__)
            return {
                "ok": False,
                "status": "error",
                "detail": f"FAISS deletion failed ({type(exc).__name__}).",
            }
