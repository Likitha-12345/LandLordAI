"""FastAPI routes for voice-to-text, text-to-voice, and voice-to-voice conversations."""

from __future__ import annotations

import io
import json
import logging
from typing import Any, Dict, List, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse, StreamingResponse
from pymongo import ASCENDING
from pymongo.database import Database

from app.ai.analysis.llm_client import GroqClientError
from app.ai.rag.embeddings import EmbeddingError
from app.ai.rag.vectorstore import VectorStoreError
from app.ai.routes.chat_routes import (
    _upsert_conversation_metadata,
    ensure_document_indexed,
    get_chat_ai_components,
)
from app.ai.schemas.chatbot_schemas import (
    SpeechFallbackResponse,
    SpeechRequest,
    TranscriptionResponse,
    VoiceConversationResponse,
)
from app.ai.voice import (
    VoiceTranscriptionError,
    run_voice_conversation,
    synthesize_speech,
    transcribe_audio,
)
from app.ai.voice.transcription import max_audio_size_bytes as _max_audio_bytes
from app.auth.dependencies import get_current_user
from app.database import collections
from app.database.mongodb import get_db
from app.documents.storage import get_storage
from app.models.document_models import utc_now
from app.security.limiter import limiter
from app.security.permissions import get_owned_document_or_404
from app.security.validation import validate_document_id

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/voice", tags=["Voice Assistant"])
speech_router = APIRouter(prefix="/speech", tags=["Speech-to-Text"])


@speech_router.post("/transcribe", response_model=TranscriptionResponse)
@router.post("/transcribe", response_model=TranscriptionResponse)
@limiter.limit("20/minute")
async def voice_transcribe(
    request: Request,
    audio: UploadFile = File(...),
    language: str = Form(default="auto"),
    current_user: Dict[str, Any] = Depends(get_current_user),
) -> TranscriptionResponse:
    """Transcribe uploaded audio into editable text using Groq Whisper."""
    _ = current_user
    limit = _max_audio_bytes()
    audio_bytes = await audio.read(limit + 1)
    try:
        result = transcribe_audio(
            audio_bytes,
            filename=audio.filename or "recording.webm",
            content_type=audio.content_type,
            language=language if language and language != "auto" else None,
            model="whisper-large-v3",
        )
    except VoiceTranscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    return TranscriptionResponse(**result)


@router.post("/speak")
@limiter.limit("30/minute")
def voice_speak(
    request: Request,
    payload: SpeechRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
):
    """Generate spoken audio via Groq TTS, or return fallback directive for browser SpeechSynthesis."""
    _ = current_user
    result = synthesize_speech(
        payload.text,
        language=payload.language,
        voice=payload.voice,
    )
    if result.get("fallback_to_browser") or not result.get("audio_bytes"):
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content=SpeechFallbackResponse(
                fallback_to_browser=True,
                provider=result.get("provider", "browser_speech_synthesis"),
                language=payload.language,
                reason=result.get("reason", "Using browser SpeechSynthesis."),
                text=result.get("text", payload.text),
            ).model_dump(),
        )

    audio_bytes = result["audio_bytes"]
    return StreamingResponse(
        io.BytesIO(audio_bytes),
        media_type=result.get("audio_mime_type", "audio/wav"),
        headers={
            "Cache-Control": "no-store",
            "X-TTS-Provider": str(result.get("provider", "groq")),
            "X-TTS-Model": str(result.get("model", "")),
            "Content-Length": str(len(audio_bytes)),
        },
    )


@router.post("/conversation", response_model=VoiceConversationResponse)
@limiter.limit("15/minute")
async def voice_conversation(
    request: Request,
    audio: UploadFile = File(...),
    document_ids: str = Form(...),
    language: str = Form(default="en"),
    conversation_id: Optional[str] = Form(default=None),
    enable_tts: bool = Form(default=True),
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
    storage: Any = Depends(get_storage),
) -> VoiceConversationResponse:
    """Full voice-to-voice pipeline: Audio -> Whisper STT -> Universal RAG -> TTS."""
    user_id = current_user["user_id"]

    # Accept JSON array or comma-separated list of document IDs
    raw_ids = (document_ids or "").strip()
    parsed_ids: List[str] = []
    if raw_ids.startswith("["):
        try:
            loaded = json.loads(raw_ids)
            if isinstance(loaded, list):
                parsed_ids = [str(x).strip() for x in loaded if str(x).strip()]
        except json.JSONDecodeError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid document_ids JSON format.",
            ) from exc
    else:
        parsed_ids = [x.strip() for x in raw_ids.split(",") if x.strip()]

    if not parsed_ids:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Select at least one document for voice conversation.",
        )
    validated_ids = [validate_document_id(did) for did in dict.fromkeys(parsed_ids)]

    llm_client, embedder, vectorstore = get_chat_ai_components()
    for did in validated_ids:
        doc = get_owned_document_or_404(db, did, user_id)
        try:
            ensure_document_indexed(
                db=db,
                storage=storage,
                doc=doc,
                user_id=user_id,
                embedder=embedder,
                vectorstore=vectorstore,
            )
        except Exception:
            logger.warning("On-demand indexing skipped for %s during voice conversation.", did)

    limit = _max_audio_bytes()
    audio_bytes = await audio.read(limit + 1)

    conv_id = (conversation_id or f"CONV-{uuid4().hex[:12].upper()}").strip()
    history = list(
        db[collections.CHAT_HISTORY]
        .find(
            {"conversation_id": conv_id, "user_id": user_id},
            {"_id": 0, "question": 1, "answer": 1, "created_at": 1},
        )
        .sort("created_at", ASCENDING)
        .limit(12)
    )

    try:
        result = run_voice_conversation(
            audio_bytes=audio_bytes,
            filename=audio.filename or "recording.webm",
            content_type=audio.content_type,
            document_ids=validated_ids,
            user_id=user_id,
            language=language or "en",
            vectorstore=vectorstore,
            embedder=embedder,
            llm_client=llm_client,
            history=history,
            enable_tts=enable_tts,
        )
    except VoiceTranscriptionError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    except (GroqClientError, EmbeddingError, VectorStoreError) as exc:
        logger.warning("Voice conversation RAG failed for user %s (%s).", user_id, type(exc).__name__)
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Voice assistant failed to generate a grounded response.",
        ) from exc

    now = utc_now()
    db[collections.CHAT_HISTORY].insert_one(
        {
            "message_id": f"MSG-{uuid4().hex[:12].upper()}",
            "conversation_id": conv_id,
            "document_id": validated_ids[0] if len(validated_ids) == 1 else conv_id,
            "document_ids": validated_ids,
            "user_id": user_id,
            "question": result["transcript"],
            "answer": result["answer"],
            "source": result["source"],
            "citations": result["citations"],
            "rag_chunks": result["rag_chunks"],
            "language": result["language"],
            "mode": "voice",
            "created_at": now,
        }
    )
    _upsert_conversation_metadata(
        db,
        conversation_id=conv_id,
        user_id=user_id,
        document_ids=validated_ids,
        language=result["language"],
        first_question=result["transcript"],
        now=now,
        increment_messages=2,
    )

    return VoiceConversationResponse(
        conversation_id=conv_id,
        document_ids=validated_ids,
        created_at=now.isoformat(),
        **result,
    )
