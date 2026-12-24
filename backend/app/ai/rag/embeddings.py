"""Hugging Face Sentence Transformers embedding wrapper with lazy loading."""

from __future__ import annotations

import logging
import os
import threading
from typing import List, Optional, Protocol

logger = logging.getLogger(__name__)

DEFAULT_EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


class EmbeddingError(RuntimeError):
    """Raised when embedding model loading or encoding fails."""


class EmbeddingProvider(Protocol):
    """Protocol implemented by SentenceTransformerEmbedder and test doubles."""

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """Embed a batch of document chunks."""
        ...

    def embed_query(self, text: str) -> List[float]:
        """Embed a single user question."""
        ...


class SentenceTransformerEmbedder:
    """Lazy-loaded Hugging Face Sentence Transformer embedding generator."""

    def __init__(self, model_name: Optional[str] = None) -> None:
        self.model_name = (
            model_name or os.getenv("EMBEDDING_MODEL", DEFAULT_EMBEDDING_MODEL)
        ).strip() or DEFAULT_EMBEDDING_MODEL
        self._model = None
        self._lock = threading.Lock()

    def _load_model(self):
        if self._model is not None:
            return self._model
        with self._lock:
            if self._model is not None:
                return self._model
            try:
                from sentence_transformers import SentenceTransformer
            except ImportError as exc:
                raise EmbeddingError(
                    "sentence-transformers is not installed. "
                    "Install it with: pip install sentence-transformers"
                ) from exc
            try:
                logger.info("Loading embedding model '%s'.", self.model_name)
                self._model = SentenceTransformer(self.model_name)
            except Exception as exc:
                logger.error("Failed to load embedding model '%s' (%s).", self.model_name, type(exc).__name__)
                raise EmbeddingError(f"Failed to load embedding model '{self.model_name}'.") from exc
        return self._model

    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        if not texts:
            return []
        model = self._load_model()
        try:
            vectors = model.encode(texts, normalize_embeddings=True, show_progress_bar=False)
            return [vec.tolist() for vec in vectors]
        except Exception as exc:
            logger.error("Embedding generation failed (%s).", type(exc).__name__)
            raise EmbeddingError("Failed to generate document embeddings.") from exc

    def embed_query(self, text: str) -> List[float]:
        cleaned = (text or "").strip()
        if not cleaned:
            raise EmbeddingError("Cannot embed an empty query.")
        vectors = self.embed_documents([cleaned])
        return vectors[0]
