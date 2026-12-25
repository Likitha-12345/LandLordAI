"""RAG pipeline exports: chunking, embeddings, FAISS/ChromaDB vector stores, and chatbot."""

from app.ai.rag.chatbot import ContractRAGChatbot
from app.ai.rag.chunking import chunk_pages, detect_clause_hint
from app.ai.rag.embeddings import EmbeddingError, EmbeddingProvider, SentenceTransformerEmbedder
from app.ai.rag.faiss_store import FAISSVectorStore
from app.ai.rag.vectorstore import ChromaVectorStore, VectorStoreError, get_vectorstore

__all__ = [
    "ChromaVectorStore",
    "ContractRAGChatbot",
    "EmbeddingError",
    "EmbeddingProvider",
    "FAISSVectorStore",
    "SentenceTransformerEmbedder",
    "VectorStoreError",
    "chunk_pages",
    "detect_clause_hint",
    "get_vectorstore",
]
