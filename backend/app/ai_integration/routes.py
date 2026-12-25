"""AI integration routes: contract analysis, RAG chat, and contract comparison."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Body, Depends, File, HTTPException, Query, Request, UploadFile, status
from pymongo import ASCENDING
from pymongo.database import Database

from app.ai_integration.service import get_ai_provider
from app.auth.dependencies import get_current_user
from app.config import get_settings
from app.database import collections
from app.database.mongodb import get_db
from app.documents.encryption import EncryptionError, decrypt_bytes, decrypt_text, encrypt_text
from app.documents.storage import StorageNotFoundError, get_storage
from app.models.document_models import utc_now
from app.schemas.analysis import AnalysisResponse, AnalysisRunRequest
from app.schemas.chat import ChatHistoryItem, ChatRequest, ChatResponse
from app.schemas.compare import CompareResponse, ComparisonSummary
from app.security.limiter import limiter
from app.security.permissions import get_owned_document_or_404
from app.security.validation import validate_document_id, validate_uploaded_file

logger = logging.getLogger(__name__)

router = APIRouter(tags=["AI Integration"])


def _iso(val: Any) -> Optional[str]:
    if isinstance(val, datetime):
        if val.tzinfo is None:
            val = val.replace(tzinfo=timezone.utc)
        return val.isoformat()
    return str(val) if val is not None else None


@router.post("/analysis/{document_id}/run", response_model=AnalysisResponse)
@limiter.limit("10/minute")
def run_analysis(
    request: Request,
    document_id: str,
    body: Optional[AnalysisRunRequest] = Body(default=None),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> AnalysisResponse:
    """Trigger extraction + structured AI contract analysis via Member 3's interface."""
    doc_id = validate_document_id(document_id)
    doc = get_owned_document_or_404(db, doc_id, current_user["user_id"])
    language = (body.language if body else doc.get("preferred_language", "en")) or "en"

    # Decrypt original file in memory for Member 3's extractor
    try:
        encrypted = storage.download_bytes(doc["gridfs_file_id"])
        file_bytes = decrypt_bytes(encrypted, associated_data=doc_id)
    except (StorageNotFoundError, EncryptionError) as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to retrieve original document for analysis.",
        ) from exc

    db[collections.DOCUMENTS].update_one(
        {"document_id": doc_id},
        {"$set": {"status": "processing", "processing_status": "processing"}},
    )

    provider = get_ai_provider()
    try:
        extracted = provider.extract_text(
            document_id=doc_id,
            file_bytes=file_bytes,
            mime_type=doc["mime_type"],
            filename=doc["filename"],
            ocr_enabled=bool(doc.get("ocr_used", False)),
        )
        extracted_str = str(extracted.get("text") or "")

        # Persist extracted text encrypted at rest with AES-256-GCM
        encrypted_text_blob = encrypt_text(extracted_str, associated_data=f"{doc_id}:text")
        now = utc_now()
        db[collections.EXTRACTED_TEXT].update_one(
            {"document_id": doc_id},
            {
                "$set": {
                    "document_id": doc_id,
                    "user_id": current_user["user_id"],
                    "encrypted_text": encrypted_text_blob,
                    "char_count": len(extracted_str),
                    "pages": extracted.get("pages") or doc.get("pages"),
                    "ocr_used": bool(extracted.get("ocr_used", False)),
                    "updated_at": now,
                }
            },
            upsert=True,
        )

        # Call Member 3's structured analysis interface
        ai_result = provider.analyze_contract(
            document_id=doc_id,
            text=extracted_str,
            filename=doc["filename"],
            language=language,
        )
    except HTTPException:
        raise
    except Exception as exc:
        logger.exception("AI analysis failed for document %s.", doc_id)
        db[collections.DOCUMENTS].update_one(
            {"document_id": doc_id},
            {"$set": {"status": "failed", "processing_status": "failed"}},
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Contract analysis service failed. Please try again later.",
        ) from exc

    analyzed_at = utc_now()
    analysis_record: Dict[str, Any] = {
        "document_id": doc_id,
        "user_id": current_user["user_id"],
        "filename": doc["filename"],
        "document_type": doc.get("document_type", "Contract / Agreement"),
        "ocr_used": bool(extracted.get("ocr_used", doc.get("ocr_used", False))),
        "status": "completed",
        "analyzed_at": analyzed_at,
        "selected_language": language,
        "provider": str(ai_result.get("provider", provider.provider_name)),
        "summary": str(ai_result.get("summary", "")),
        "parties": list(ai_result.get("parties") or []),
        "important_dates": list(ai_result.get("important_dates") or []),
        "obligations": list(ai_result.get("obligations") or []),
        "payment_terms": list(ai_result.get("payment_terms") or []),
        "clauses": list(ai_result.get("clauses") or []),
        "confidentiality_conditions": list(ai_result.get("confidentiality_conditions") or []),
        "termination_conditions": list(ai_result.get("termination_conditions") or []),
        "potential_risks": list(ai_result.get("potential_risks") or []),
        "source_references": list(ai_result.get("source_references") or []),
        "sections": list(ai_result.get("sections") or []),
        "glossary": list(ai_result.get("glossary") or []),
        "checklist": list(ai_result.get("checklist") or []),
    }

    db[collections.CONTRACT_ANALYSIS].update_one(
        {"document_id": doc_id},
        {
            "$set": {
                **analysis_record,
                f"localized_analyses.{language}": {
                    k: v for k, v in analysis_record.items() if k != "user_id"
                },
            }
        },
        upsert=True,
    )

    external_refs = list(ai_result.get("external_ai_file_refs") or [])
    doc_update: Dict[str, Any] = {
        "status": "completed",
        "processing_status": "completed",
        "report_status": "ready",
        "report_generated_at": analyzed_at,
        "pages": extracted.get("pages") or doc.get("pages"),
    }
    if external_refs:
        doc_update["external_ai_file_refs"] = external_refs
    db[collections.DOCUMENTS].update_one({"document_id": doc_id}, {"$set": doc_update})

    response_payload = {k: v for k, v in analysis_record.items() if k != "user_id"}
    response_payload["analyzed_at"] = _iso(analyzed_at)
    return AnalysisResponse(**response_payload)


@router.get("/analysis/{document_id}", response_model=AnalysisResponse)
def get_analysis(
    document_id: str,
    lang: str = Query(default="en", min_length=2, max_length=16),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> AnalysisResponse:
    """Retrieve stored contract analysis for an owned document."""
    doc_id = validate_document_id(document_id)
    doc = get_owned_document_or_404(db, doc_id, current_user["user_id"])

    record = db[collections.CONTRACT_ANALYSIS].find_one(
        {"document_id": doc_id, "user_id": current_user["user_id"]},
        {"_id": 0, "user_id": 0},
    )
    if not record:
        return AnalysisResponse(
            document_id=doc_id,
            filename=doc["filename"],
            document_type=doc.get("document_type", "Contract / Agreement"),
            ocr_used=bool(doc.get("ocr_used", False)),
            status=doc.get("status", "uploaded"),
            selected_language=lang,
            provider="none",
        )

    localized_map = record.get("localized_analyses") or {}
    if lang in localized_map and isinstance(localized_map[lang], dict):
        loc_record = dict(localized_map[lang])
        loc_record["analyzed_at"] = _iso(loc_record.get("analyzed_at") or record.get("analyzed_at"))
        loc_record["selected_language"] = lang
        return AnalysisResponse(**loc_record)

    record["analyzed_at"] = _iso(record.get("analyzed_at"))
    record["selected_language"] = record.get("selected_language", "en")
    return AnalysisResponse(**record)


@router.post("/chat/{document_id}", response_model=ChatResponse)
@limiter.limit("30/minute")
def chat_with_document(
    request: Request,
    document_id: str,
    payload: ChatRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> ChatResponse:
    """Ask a RAG-grounded question about an owned contract and save chat history."""
    doc_id = validate_document_id(document_id)
    get_owned_document_or_404(db, doc_id, current_user["user_id"])

    analysis = db[collections.CONTRACT_ANALYSIS].find_one(
        {"document_id": doc_id, "user_id": current_user["user_id"]},
        {"_id": 0, "user_id": 0},
    )
    history_cursor = (
        db[collections.CHAT_HISTORY]
        .find(
            {"document_id": doc_id, "user_id": current_user["user_id"]},
            {"_id": 0, "question": 1, "answer": 1, "source": 1, "created_at": 1},
        )
        .sort("created_at", ASCENDING)
        .limit(20)
    )
    history = list(history_cursor)

    provider = get_ai_provider()
    try:
        ai_reply = provider.chat_with_contract(
            document_id=doc_id,
            question=payload.question,
            language=payload.language,
            analysis=analysis,
            history=history,
        )
    except Exception as exc:
        logger.exception("AI chat failed for document %s.", doc_id)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Contract chat service failed. Please try again later.",
        ) from exc

    now = utc_now()
    chat_record = {
        "document_id": doc_id,
        "user_id": current_user["user_id"],
        "question": payload.question,
        "answer": str(ai_reply.get("answer", "")),
        "source": ai_reply.get("source"),
        "rag_chunks": list(ai_reply.get("rag_chunks") or []),
        "retrieval_mode": str(ai_reply.get("retrieval_mode", "RAG (Clause-Grounded Retrieval)")),
        "language": payload.language,
        "provider": str(ai_reply.get("provider", provider.provider_name)),
        "created_at": now,
    }
    db[collections.CHAT_HISTORY].insert_one(chat_record)

    return ChatResponse(
        document_id=doc_id,
        question=chat_record["question"],
        answer=chat_record["answer"],
        source=chat_record["source"],
        rag_chunks=chat_record["rag_chunks"],
        retrieval_mode=chat_record["retrieval_mode"],
        language=chat_record["language"],
        provider=chat_record["provider"],
        created_at=now.isoformat(),
    )


@router.get("/chat/{document_id}/history", response_model=List[ChatHistoryItem])
def get_chat_history(
    document_id: str,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> List[ChatHistoryItem]:
    """Return prior chat messages for an owned document."""
    doc_id = validate_document_id(document_id)
    get_owned_document_or_404(db, doc_id, current_user["user_id"])

    cursor = (
        db[collections.CHAT_HISTORY]
        .find(
            {"document_id": doc_id, "user_id": current_user["user_id"]},
            {"_id": 0, "user_id": 0, "document_id": 0},
        )
        .sort("created_at", ASCENDING)
    )
    items: List[ChatHistoryItem] = []
    for row in cursor:
        items.append(
            ChatHistoryItem(
                question=row["question"],
                answer=row["answer"],
                source=row.get("source"),
                rag_chunks=list(row.get("rag_chunks") or []),
                language=row.get("language", "en"),
                created_at=_iso(row.get("created_at")) or "",
            )
        )
    return items


@router.post("/compare", response_model=CompareResponse)
@limiter.limit("10/minute")
async def compare_contracts(
    request: Request,
    file1: UploadFile = File(...),
    file2: UploadFile = File(...),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> CompareResponse:
    """Validate and compare two uploaded PDF/DOCX contracts via Member 3's interface."""
    settings = get_settings()
    raw1 = await file1.read(settings.max_upload_size_bytes + 1)
    raw2 = await file2.read(settings.max_upload_size_bytes + 1)

    v1 = validate_uploaded_file(
        raw_filename=file1.filename,
        content_type=file1.content_type,
        content=raw1,
        max_size_bytes=settings.max_upload_size_bytes,
    )
    v2 = validate_uploaded_file(
        raw_filename=file2.filename,
        content_type=file2.content_type,
        content=raw2,
        max_size_bytes=settings.max_upload_size_bytes,
    )

    provider = get_ai_provider()
    try:
        result = provider.compare_contracts(
            file1_bytes=v1.content,
            file1_name=v1.filename,
            file1_mime=v1.mime_type,
            file2_bytes=v2.content,
            file2_name=v2.filename,
            file2_mime=v2.mime_type,
        )
    except Exception as exc:
        logger.exception("Contract comparison failed for user %s.", current_user["user_id"])
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Contract comparison service failed. Please try again later.",
        ) from exc

    summary_data = result.get("summary") or {}
    return CompareResponse(
        original_filename=result.get("original_filename", v1.filename),
        revised_filename=result.get("revised_filename", v2.filename),
        compared_at=result.get("compared_at", utc_now().isoformat()),
        provider=str(result.get("provider", provider.provider_name)),
        summary=ComparisonSummary(**summary_data),
        changes=list(result.get("changes") or []),
    )


def get_decrypted_extracted_text(db: Database, document_id: str, user_id: str) -> Optional[str]:
    """Helper for Member 3 to safely retrieve decrypted extracted text for an owned doc."""
    record = db[collections.EXTRACTED_TEXT].find_one(
        {"document_id": document_id, "user_id": user_id}
    )
    if not record or "encrypted_text" not in record:
        return None
    return decrypt_text(record["encrypted_text"], associated_data=f"{document_id}:text")
