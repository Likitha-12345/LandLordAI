"""Shared Groq Cloud API client with retries, timeouts, safe logging, and JSON parsing."""

from __future__ import annotations

import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional

from app.ai.schemas.analysis_schema import PageContent
from app.config import get_settings

logger = logging.getLogger(__name__)

DEFAULT_GROQ_MODEL = "openai/gpt-oss-120b"
DEFAULT_TIMEOUT_SECONDS = 45.0
DEFAULT_MAX_RETRIES = 2
MAX_CONTEXT_CHARS = 28000

_JSON_FENCE_RE = re.compile(r"```(?:json)?\s*([\s\S]*?)```", re.IGNORECASE)


class GroqClientError(RuntimeError):
    """Base error for Groq integration failures."""


class GroqConfigurationError(GroqClientError):
    """Raised when GROQ_API_KEY or the groq SDK is not configured."""


class GroqRateLimitError(GroqClientError):
    """Raised when Groq rate limits persist after retries."""


class GroqAPIError(GroqClientError):
    """Raised on Groq network, timeout, or upstream server errors."""


class GroqResponseError(GroqClientError):
    """Raised when Groq returns an empty or invalid response."""


def format_pages_for_prompt(
    pages: List[PageContent],
    *,
    max_chars: int = MAX_CONTEXT_CHARS,
) -> str:
    """Format page-wise text with clear [Page N] headers, bounded for token safety."""
    parts: List[str] = []
    total = 0
    for page in pages:
        body = (page.text or "").strip()
        if not body:
            continue
        block = f"[Page {page.page}]\n{body}"
        if total + len(block) > max_chars:
            remaining = max_chars - total
            if remaining > 200:
                parts.append(block[:remaining] + "\n...[truncated due to length]...")
            break
        parts.append(block)
        total += len(block) + 2
    return "\n\n".join(parts)


def parse_json_payload(raw_text: str) -> Dict[str, Any]:
    """Parse a JSON object returned by an LLM, tolerating markdown code fences."""
    cleaned = (raw_text or "").strip()
    if not cleaned:
        raise GroqResponseError("Groq returned an empty response.")

    try:
        parsed = json.loads(cleaned)
        if isinstance(parsed, dict):
            return parsed
        return {"items": parsed}
    except json.JSONDecodeError:
        pass

    fence_match = _JSON_FENCE_RE.search(cleaned)
    if fence_match:
        try:
            parsed = json.loads(fence_match.group(1).strip())
            if isinstance(parsed, dict):
                return parsed
            return {"items": parsed}
        except json.JSONDecodeError:
            pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            if isinstance(parsed, dict):
                return parsed
        except json.JSONDecodeError:
            pass

    raise GroqResponseError("Groq returned invalid JSON that could not be parsed.")


def _language_instruction(language: str) -> str:
    code = (language or "en").strip().lower()
    if code in ("", "auto"):
        return (
            "Automatically detect the language of the user's question and respond in that exact "
            "same language (English, Telugu, Hindi, Tamil, Kannada, Malayalam, etc.). "
            "Keep exact names, dates, currencies, amounts, and verbatim legal excerpts unchanged."
        )
    if code.startswith("en"):
        return "Respond in simple, clear English."
    return (
        f"Respond in the language with code '{code}' using simple, clear phrasing. "
        "Keep exact names, dates, currencies, amounts, and verbatim legal excerpts unchanged."
    )


class GroqLLMClient:
    """Thin, safe wrapper around the official Groq Python SDK."""

    def __init__(
        self,
        *,
        api_key: Optional[str] = None,
        model: Optional[str] = None,
        timeout: Optional[float] = None,
        max_retries: int = DEFAULT_MAX_RETRIES,
        sdk_client: Optional[Any] = None,
    ) -> None:
        settings = get_settings()
        self._api_key = (api_key if api_key is not None else settings.groq_api_key).strip()
        self.model = (model or os.getenv("GROQ_MODEL", DEFAULT_GROQ_MODEL)).strip() or DEFAULT_GROQ_MODEL
        env_timeout = os.getenv("GROQ_TIMEOUT_SECONDS", "")
        if timeout is not None:
            self.timeout = float(timeout)
        elif env_timeout:
            try:
                self.timeout = max(5.0, float(env_timeout))
            except ValueError:
                self.timeout = DEFAULT_TIMEOUT_SECONDS
        else:
            self.timeout = DEFAULT_TIMEOUT_SECONDS
        self.max_retries = max(0, max_retries)
        self._sdk_client = sdk_client

    def _get_client(self) -> Any:
        if self._sdk_client is not None:
            return self._sdk_client
        if not self._api_key:
            raise GroqConfigurationError(
                "GROQ_API_KEY is not configured. Set GROQ_API_KEY in the backend environment."
            )
        try:
            from groq import Groq
        except ImportError as exc:
            raise GroqConfigurationError(
                "The 'groq' package is not installed. Install it with: pip install groq"
            ) from exc

        self._sdk_client = Groq(api_key=self._api_key, timeout=self.timeout, max_retries=0)
        return self._sdk_client

    def complete_text(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        json_mode: bool = False,
    ) -> str:
        """Send a chat completion request to Groq with safe error and retry handling."""
        client = self._get_client()
        kwargs: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": max_tokens,
        }
        if json_mode:
            kwargs["response_format"] = {"type": "json_object"}

        last_exc: Optional[Exception] = None
        for attempt in range(self.max_retries + 1):
            start_ts = time.monotonic()
            try:
                response = client.chat.completions.create(**kwargs)
                elapsed_ms = int((time.monotonic() - start_ts) * 1000)
                choices = getattr(response, "choices", None) or []
                if not choices:
                    raise GroqResponseError("Groq returned no completion choices.")
                message = getattr(choices[0], "message", None)
                content = (getattr(message, "content", None) or "").strip()
                if not content:
                    raise GroqResponseError("Groq returned an empty message.")
                logger.info("Groq completion succeeded (model=%s, latency_ms=%d).", self.model, elapsed_ms)
                return content
            except GroqResponseError:
                raise
            except Exception as exc:
                last_exc = exc
                exc_name = type(exc).__name__
                status_code = getattr(exc, "status_code", None)
                is_rate_limit = status_code == 429 or "ratelimit" in exc_name.lower()
                is_timeout = "timeout" in exc_name.lower()
                is_retryable_server = isinstance(status_code, int) and 500 <= status_code < 600

                logger.warning(
                    "Groq API call failed (attempt=%d/%d, model=%s, error=%s, status=%s).",
                    attempt + 1,
                    self.max_retries + 1,
                    self.model,
                    exc_name,
                    status_code,
                )

                if attempt < self.max_retries and (is_rate_limit or is_timeout or is_retryable_server):
                    delay = min(4.0, 0.75 * (2**attempt))
                    if is_rate_limit:
                        msg = str(exc)
                        wait_match = re.search(r"try again in\s+(\d+(?:\.\d+)?)s", msg, re.IGNORECASE)
                        if wait_match:
                            delay = min(20.0, float(wait_match.group(1)) + 0.5)
                    time.sleep(delay)
                    continue

                if is_rate_limit:
                    raise GroqRateLimitError(
                        "Groq API rate limit exceeded. Please try again shortly."
                    ) from exc
                if is_timeout:
                    raise GroqAPIError(
                        "Groq API request timed out. Please try again."
                    ) from exc
                raise GroqAPIError(
                    f"Groq API request failed ({exc_name})."
                ) from exc

        raise GroqAPIError(f"Groq API request failed ({type(last_exc).__name__}).")

    def complete_json(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        temperature: float = 0.05,
        max_tokens: int = 2048,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Request a strict JSON object from Groq and parse it safely."""
        full_system = (
            f"{system_prompt}\n"
            "IMPORTANT RULES:\n"
            "- Output ONLY a valid JSON object matching the requested schema.\n"
            "- Ground every fact strictly in the provided contract text.\n"
            "- Never invent missing dates, amounts, names, contact details, or clauses.\n"
            "- Do NOT claim a contract is legally valid or invalid, and do NOT give legal advice.\n"
            f"- {_language_instruction(language)}"
        )
        raw = self.complete_text(
            system_prompt=full_system,
            user_prompt=user_prompt,
            temperature=temperature,
            max_tokens=max_tokens,
            json_mode=True,
        )
        return parse_json_payload(raw)


def coerce_page(value: Any) -> Optional[int]:
    """Safely convert an LLM-provided page field to a positive integer or None."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value >= 1 else None
    if isinstance(value, str):
        match = re.search(r"\d+", value)
        if match:
            num = int(match.group(0))
            return num if num >= 1 else None
    return None
