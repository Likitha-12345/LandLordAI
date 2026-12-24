"""Pydantic schemas for contract chat endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    question: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="en", min_length=2, max_length=16)

    @field_validator("question")
    @classmethod
    def strip_question(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Question cannot be empty.")
        return cleaned


class ChatResponse(BaseModel):
    document_id: str
    question: str
    answer: str
    source: Optional[str] = None
    rag_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    retrieval_mode: str = "RAG (Clause-Grounded Retrieval)"
    language: str = "en"
    provider: str = "integration_stub"
    created_at: str


class ChatHistoryItem(BaseModel):
    question: str
    answer: str
    source: Optional[str] = None
    rag_chunks: List[Dict[str, Any]] = Field(default_factory=list)
    language: str = "en"
    created_at: str
