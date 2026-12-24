"""Pydantic schemas for document management endpoints."""

from __future__ import annotations

from typing import Optional

from pydantic import BaseModel


class DocumentOut(BaseModel):
    document_id: str
    filename: str
    document_type: str
    file_size: int
    mime_type: str
    pages: Optional[int] = None
    is_scanned: bool = False
    ocr_used: bool = False
    preferred_language: str = "en"
    upload_date: Optional[str] = None
    expires_at: Optional[str] = None
    status: str
    processing_status: str
    encryption_status: str
    report_status: str = "pending"
    report_generated_at: Optional[str] = None


class UploadDocumentResponse(BaseModel):
    document_id: str
    filename: str
    status: str
    is_scanned: bool = False
    expires_at: Optional[str] = None
    document: DocumentOut


class DeleteDocumentResponse(BaseModel):
    document_id: str
    deleted: bool
    status: str
    message: str
