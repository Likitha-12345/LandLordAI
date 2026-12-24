"""Pydantic schemas for contract comparison endpoint."""

from __future__ import annotations

from typing import Any, Dict, List

from pydantic import BaseModel, Field


class ComparisonSummary(BaseModel):
    total_changes: int = 0
    added: int = 0
    deleted: int = 0
    modified: int = 0
    overview: str = ""


class CompareResponse(BaseModel):
    original_filename: str
    revised_filename: str
    compared_at: str
    provider: str = "integration_stub"
    summary: ComparisonSummary
    changes: List[Dict[str, Any]] = Field(default_factory=list)
