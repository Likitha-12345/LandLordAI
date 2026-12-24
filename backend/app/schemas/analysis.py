"""Pydantic schemas for contract analysis endpoints."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field


class AnalysisRunRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    language: str = Field(default="en", min_length=2, max_length=16)


class AnalysisResponse(BaseModel):
    model_config = ConfigDict(extra="allow")

    document_id: str
    filename: str = ""
    document_type: str = "Contract / Agreement"
    ocr_used: bool = False
    status: str
    analyzed_at: Optional[str] = None
    selected_language: str = "en"
    provider: str = "integration_stub"
    summary: str = ""
    parties: List[Dict[str, Any]] = Field(default_factory=list)
    important_dates: List[Dict[str, Any]] = Field(default_factory=list)
    obligations: List[Dict[str, Any]] = Field(default_factory=list)
    payment_terms: List[Dict[str, Any]] = Field(default_factory=list)
    clauses: List[Dict[str, Any]] = Field(default_factory=list)
    confidentiality_conditions: List[Dict[str, Any]] = Field(default_factory=list)
    termination_conditions: List[Dict[str, Any]] = Field(default_factory=list)
    potential_risks: List[Dict[str, Any]] = Field(default_factory=list)
    source_references: List[Dict[str, Any]] = Field(default_factory=list)
    sections: List[Dict[str, Any]] = Field(default_factory=list)
    glossary: List[Dict[str, Any]] = Field(default_factory=list)
    checklist: List[Dict[str, Any]] = Field(default_factory=list)
