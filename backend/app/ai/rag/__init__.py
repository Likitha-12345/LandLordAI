"""RAG pipeline exports: chunking, embeddings, ChromaDB vector store, and chatbot."""

from app.ai.rag.chatbot import ContractRAGChatbot
from app.ai.rag.chunking import chunk_pages, detect_clause_hint
from app.ai.rag.embeddings import EmbeddingError, EmbeddingProvider, SentenceTransformerEmbedder
from app.ai.rag.vectorstore import ChromaVectorStore, VectorStoreError

__all__ = [
    "ChromaVectorStore",
    "ContractRAGChatbot",
    "EmbeddingError",
    "EmbeddingProvider",
    "SentenceTransformerEmbedder",
    "VectorStoreError",
    "chunk_pages",
    "detect_clause_hint",
]
