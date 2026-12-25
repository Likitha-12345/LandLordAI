"""Groq Orpheus text-to-speech with automatic browser SpeechSynthesis fallback."""

from __future__ import annotations

import logging
import os
import re
from typing import Any, Dict, Optional

from app.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_TTS_MODEL = "canopylabs/orpheus-v1-english"
DEFAULT_TTS_VOICE = "autumn"
DEFAULT_TTS_FORMAT = "wav"
MAX_TTS_CHARS = 3500

# Languages currently supported by canopylabs/orpheus-v1-english
_ORPHEUS_ENGLISH_LANGS = {"en", "en-us", "en-gb", "en-in", "english"}


def _prepare_tts_text(text: str, max_chars: int = MAX_TTS_CHARS) -> str:
    """Strip markdown symbols and bound length for clean spoken output."""
    cleaned = re.sub(r"[*_`#]+", "", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if len(cleaned) > max_chars:
        cleaned = cleaned[:max_chars].rsplit(" ", 1)[0] + "..."
    return cleaned


def synthesize_speech(
    text: str,
    *,
    language: str = "en",
    voice: Optional[str] = None,
    model: Optional[str] = None,
    sdk_client: Optional[Any] = None,
) -> Dict[str, Any]:
    """Generate audio with Groq TTS when supported, or signal browser SpeechSynthesis fallback."""
    spoken_text = _prepare_tts_text(text)
    if not spoken_text:
        return {
            "ok": False,
            "fallback_to_browser": True,
            "provider": "browser_speech_synthesis",
            "language": language,
            "reason": "No readable text available to synthesize.",
            "text": "",
        }

    provider = os.getenv("VOICE_TTS_PROVIDER", "groq").strip().lower()
    lang_norm = (language or "en").strip().lower()
    chosen_model = (model or os.getenv("GROQ_TTS_MODEL", DEFAULT_TTS_MODEL)).strip() or DEFAULT_TTS_MODEL
    chosen_voice = (voice or os.getenv("GROQ_TTS_VOICE", DEFAULT_TTS_VOICE)).strip() or DEFAULT_TTS_VOICE

    if provider in ("browser", "webspeech", "none"):
        return {
            "ok": True,
            "fallback_to_browser": True,
            "provider": "browser_speech_synthesis",
            "language": language,
            "reason": "Browser SpeechSynthesis is configured as the TTS provider.",
            "text": spoken_text,
        }

    # Honest language support check: orpheus-v1-english supports English only.
    if "english" in chosen_model.lower() and lang_norm not in _ORPHEUS_ENGLISH_LANGS and not lang_norm.startswith("en-"):
        return {
            "ok": True,
            "fallback_to_browser": True,
            "provider": "browser_speech_synthesis",
            "language": language,
            "reason": (
                f"Groq model '{chosen_model}' supports English only; using browser "
                f"SpeechSynthesis for language '{language}'."
            ),
            "text": spoken_text,
        }

    client = sdk_client
    if client is None:
        api_key = get_settings().groq_api_key.strip()
        if not api_key:
            return {
                "ok": True,
                "fallback_to_browser": True,
                "provider": "browser_speech_synthesis",
                "language": language,
                "reason": "GROQ_API_KEY is not configured; using browser SpeechSynthesis.",
                "text": spoken_text,
            }
        from groq import Groq

        client = Groq(api_key=api_key, timeout=30.0, max_retries=0)

    try:
        resp = client.audio.speech.create(
            model=chosen_model,
            voice=chosen_voice,
            input=spoken_text,
            response_format=DEFAULT_TTS_FORMAT,
        )
        audio_bytes = resp.read()
        if not audio_bytes:
            raise RuntimeError("Empty audio response")
        logger.info("Groq TTS succeeded (model=%s, bytes=%d).", chosen_model, len(audio_bytes))
        return {
            "ok": True,
            "fallback_to_browser": False,
            "provider": "groq",
            "model": chosen_model,
            "voice": chosen_voice,
            "audio_bytes": audio_bytes,
            "audio_mime_type": "audio/wav",
            "language": language,
        }
    except Exception as exc:
        err_text = str(exc)
        exc_name = type(exc).__name__
        logger.warning("Groq TTS unavailable (model=%s, error=%s); using browser fallback.", chosen_model, exc_name)
        if "model_terms_required" in err_text or "terms acceptance" in err_text.lower():
            reason = (
                f"Groq TTS model '{chosen_model}' requires one-time terms acceptance in Groq Console. "
                "Using browser SpeechSynthesis instead."
            )
        elif getattr(exc, "status_code", None) == 429 or "ratelimit" in exc_name.lower():
            reason = "Groq TTS rate limit reached; using browser SpeechSynthesis."
        else:
            reason = f"Groq TTS is currently unavailable ({exc_name}); using browser SpeechSynthesis."
        return {
            "ok": True,
            "fallback_to_browser": True,
            "provider": "browser_speech_synthesis",
            "language": language,
            "reason": reason,
            "text": spoken_text,
        }
