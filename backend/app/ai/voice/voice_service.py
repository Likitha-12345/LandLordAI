"""End-to-end voice-to-voice conversation service reusing the universal RAG chatbot."""

from __future__ import annotations

import base64
from typing import Any, Dict, List, Optional

from app.ai.analysis.llm_client import GroqLLMClient
from app.ai.rag.embeddings import EmbeddingProvider
from app.ai.rag.retrieval import answer_across_documents
from app.ai.rag.vectorstore import ChromaVectorStore
from app.ai.voice.speech_generation import synthesize_speech
from app.ai.voice.transcription import transcribe_audio


def run_voice_conversation(
    *,
    audio_bytes: bytes,
    filename: str,
    content_type: Optional[str],
    document_ids: List[str],
    user_id: str,
    language: str,
    vectorstore: ChromaVectorStore,
    embedder: EmbeddingProvider,
    llm_client: GroqLLMClient,
    history: Optional[List[Dict[str, Any]]] = None,
    stt_sdk_client: Optional[Any] = None,
    tts_sdk_client: Optional[Any] = None,
    enable_tts: bool = True,
) -> Dict[str, Any]:
    """Pipeline: Audio -> Groq Whisper STT -> Universal RAG (GPT-OSS 120B) -> TTS."""
    stt_result = transcribe_audio(
        audio_bytes,
        filename=filename,
        content_type=content_type,
        language=language if language and language != "auto" else None,
        sdk_client=stt_sdk_client,
    )
    transcript = stt_result["text"]
    effective_lang = language if language and language != "auto" else (stt_result.get("detected_language") or "en")

    rag_result = answer_across_documents(
        vectorstore=vectorstore,
        embedder=embedder,
        llm_client=llm_client,
        document_ids=document_ids,
        user_id=user_id,
        question=transcript,
        language=effective_lang,
        history=history,
    )

    tts_result: Dict[str, Any]
    if enable_tts:
        tts_result = synthesize_speech(
            rag_result["answer"],
            language=effective_lang,
            sdk_client=tts_sdk_client,
        )
    else:
        tts_result = {
            "provider": "disabled",
            "fallback_to_browser": False,
            "reason": None,
        }

    audio_b64 = None
    audio_mime = None
    if not tts_result.get("fallback_to_browser") and tts_result.get("audio_bytes"):
        audio_b64 = base64.b64encode(tts_result["audio_bytes"]).decode("ascii")
        audio_mime = tts_result.get("audio_mime_type", "audio/wav")

    return {
        "transcript": transcript,
        "detected_language": stt_result.get("detected_language"),
        "stt_model": stt_result["model"],
        "language": effective_lang,
        "answer": rag_result["answer"],
        "source": rag_result["source"],
        "citations": rag_result["citations"],
        "rag_chunks": rag_result["rag_chunks"],
        "not_found_in_document": rag_result["not_found_in_document"],
        "tts_provider": tts_result.get("provider", "browser_speech_synthesis"),
        "audio_base64": audio_b64,
        "audio_mime_type": audio_mime,
        "fallback_to_browser": bool(tts_result.get("fallback_to_browser", False)),
        "tts_fallback_reason": tts_result.get("reason"),
    }
