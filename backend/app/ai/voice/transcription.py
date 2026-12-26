"""Groq Whisper speech-to-text (voice-to-text) transcription module."""

from __future__ import annotations

import logging
import os
from pathlib import Path
from typing import Any, Dict, Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_STT_MODEL = "whisper-large-v3"
DEFAULT_MAX_AUDIO_MB = 25

_LANGUAGE_NAME_TO_CODE = {
    "english": "en",
    "en": "en",
    "telugu": "te",
    "te": "te",
    "hindi": "hi",
    "hi": "hi",
    "urdu": "ur",
    "ur": "ur",
    "kannada": "kn",
    "kn": "kn",
    "tamil": "ta",
    "ta": "ta",
    "malayalam": "ml",
    "ml": "ml",
    "bengali": "bn",
    "bn": "bn",
    "marathi": "mr",
    "mr": "mr",
    "gujarati": "gu",
    "gu": "gu",
    "punjabi": "pa",
    "pa": "pa",
}


def _normalize_language_code(raw: Optional[str]) -> Optional[str]:
    if not raw:
        return None
    cleaned = str(raw).strip().lower().split("-")[0]
    return _LANGUAGE_NAME_TO_CODE.get(cleaned, cleaned if len(cleaned) == 2 else None)


def _detect_script_language(text: str) -> Optional[str]:
    """Infer dominant script language from Unicode ranges for consistency checks."""
    counts = {
        "te": 0,  # Telugu
        "kn": 0,  # Kannada
        "ta": 0,  # Tamil
        "ml": 0,  # Malayalam
        "bn": 0,  # Bengali
        "gu": 0,  # Gujarati
        "hi": 0,  # Devanagari (Hindi / Marathi)
        "ur": 0,  # Arabic / Urdu
        "en": 0,  # Latin
    }
    for ch in text:
        code = ord(ch)
        if 0x0C00 <= code <= 0x0C7F:
            counts["te"] += 1
        elif 0x0C80 <= code <= 0x0CFF:
            counts["kn"] += 1
        elif 0x0B80 <= code <= 0x0BFF:
            counts["ta"] += 1
        elif 0x0D00 <= code <= 0x0D7F:
            counts["ml"] += 1
        elif 0x0980 <= code <= 0x09FF:
            counts["bn"] += 1
        elif 0x0A80 <= code <= 0x0AFF:
            counts["gu"] += 1
        elif 0x0900 <= code <= 0x097F:
            counts["hi"] += 1
        elif 0x0600 <= code <= 0x06FF:
            counts["ur"] += 1
        elif ("a" <= ch <= "z") or ("A" <= ch <= "Z"):
            counts["en"] += 1
    best_lang, best_count = max(counts.items(), key=lambda item: item[1])
    return best_lang if best_count > 0 else None

ALLOWED_AUDIO_EXTENSIONS = {".webm", ".wav", ".mp3", ".m4a", ".ogg", ".oga", ".flac", ".mp4", ".mpeg", ".mpga"}
ALLOWED_AUDIO_MIMES = {
    "audio/webm",
    "video/webm",  # Some browsers label MediaRecorder webm as video/webm
    "audio/wav",
    "audio/x-wav",
    "audio/wave",
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/x-m4a",
    "audio/m4a",
    "audio/ogg",
    "audio/opus",
    "audio/flac",
    "application/octet-stream",
}


class VoiceTranscriptionError(RuntimeError):
    """Raised when audio validation fails or Groq Whisper transcription errors."""

    def __init__(self, message: str, *, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


def max_audio_size_bytes() -> int:
    raw = os.getenv("MAX_AUDIO_SIZE_MB", str(DEFAULT_MAX_AUDIO_MB))
    try:
        mb = max(1, min(25, int(raw)))
    except ValueError:
        mb = DEFAULT_MAX_AUDIO_MB
    return mb * 1024 * 1024


def validate_audio_upload(
    *,
    filename: Optional[str],
    content_type: Optional[str],
    audio_bytes: bytes,
) -> tuple[str, str]:
    """Validate audio recording size, extension, and MIME type."""
    if not audio_bytes:
        raise VoiceTranscriptionError("Recorded audio is empty. Please speak and try again.", status_code=400)

    limit = max_audio_size_bytes()
    if len(audio_bytes) > limit:
        raise VoiceTranscriptionError(
            f"Audio file exceeds the {limit // (1024 * 1024)} MB limit.",
            status_code=413,
        )

    safe_name = os.path.basename((filename or "recording.webm").replace("\\", "/")) or "recording.webm"
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_AUDIO_EXTENSIONS:
        raise VoiceTranscriptionError(
            f"Unsupported audio format '{ext or 'unknown'}'. Use WebM, WAV, MP3, M4A, OGG, or FLAC.",
            status_code=400,
        )

    if content_type:
        mime = content_type.split(";")[0].strip().lower()
        if mime not in ALLOWED_AUDIO_MIMES:
            raise VoiceTranscriptionError(
                f"Unsupported audio MIME type '{mime}'.",
                status_code=400,
            )
    else:
        mime = "audio/webm"

    return safe_name, mime


def transcribe_audio(
    audio_bytes: bytes,
    *,
    filename: str = "recording.webm",
    content_type: Optional[str] = "audio/webm",
    language: Optional[str] = None,
    model: Optional[str] = None,
    sdk_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Transcribe speech audio into text using Groq Whisper."""
    safe_name, _ = validate_audio_upload(
        filename=filename,
        content_type=content_type,
        audio_bytes=audio_bytes,
    )

    chosen_model = (model or os.getenv("GROQ_STT_MODEL", DEFAULT_STT_MODEL)).strip() or DEFAULT_STT_MODEL
    provider = os.getenv("VOICE_STT_PROVIDER", "groq").strip().lower()
    if provider != "groq" and sdk_client is None:
        raise VoiceTranscriptionError(
            f"Configured VOICE_STT_PROVIDER '{provider}' is not supported. Use 'groq'.",
            status_code=501,
        )

    client = sdk_client
    if client is None:
        api_key = get_settings().groq_api_key.strip()
        if not api_key:
            raise VoiceTranscriptionError(
                "GROQ_API_KEY is not configured for voice transcription.",
                status_code=503,
            )
        from groq import Groq

        client = Groq(api_key=api_key, timeout=45.0, max_retries=1)

    kwargs: Dict[str, Any] = {
        "file": (safe_name, audio_bytes),
        "model": chosen_model,
        "response_format": "verbose_json",
    }
    clean_lang = (language or "").strip().lower()
    # Let Whisper auto-detect when blank or "auto"; otherwise pass ISO-639-1 base code (en, hi, te, etc.)
    if clean_lang and clean_lang != "auto":
        kwargs["language"] = clean_lang.split("-")[0]

    try:
        resp = client.audio.transcriptions.create(**kwargs)
    except Exception as exc:
        status_code = getattr(exc, "status_code", None)
        exc_name = type(exc).__name__
        logger.warning("Groq Whisper transcription failed (model=%s, error=%s, status=%s).", chosen_model, exc_name, status_code)
        if status_code == 429 or "ratelimit" in exc_name.lower():
            raise VoiceTranscriptionError(
                "Voice transcription rate limit reached. Please wait a moment and try again.",
                status_code=429,
            ) from exc
        raise VoiceTranscriptionError(
            f"Unable to transcribe audio ({exc_name}). Please try recording again.",
            status_code=502,
        ) from exc

    text = (getattr(resp, "text", None) or (resp.get("text") if isinstance(resp, dict) else "") or "").strip()
    raw_detected_lang = (
        getattr(resp, "language", None)
        or (resp.get("language") if isinstance(resp, dict) else None)
    )
    if not text:
        raise VoiceTranscriptionError(
            "No speech could be recognized in the recording. Please speak clearly and try again.",
            status_code=422,
        )

    normalized_detected = _normalize_language_code(raw_detected_lang)
    script_lang = _detect_script_language(text)
    if clean_lang and clean_lang != "auto":
        resolved_lang = clean_lang.split("-")[0]
    elif script_lang and script_lang != "en":
        if script_lang == "hi" and normalized_detected == "mr":
            resolved_lang = "mr"
        else:
            resolved_lang = script_lang
    else:
        resolved_lang = normalized_detected or script_lang or "en"

    logger.info(
        "Whisper transcription succeeded (model=%s, lang=%s, raw_detected=%s, chars=%d).",
        chosen_model,
        resolved_lang,
        raw_detected_lang,
        len(text),
    )
    return {
        "text": text,
        "language": resolved_lang,
        "detected_language": normalized_detected or raw_detected_lang,
        "model": chosen_model,
        "provider": "groq",
    }
