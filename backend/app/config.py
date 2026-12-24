"""Centralized environment-based configuration for the backend service."""

from __future__ import annotations

import base64
import binascii
from functools import lru_cache
from typing import List

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env file."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # Environment
    app_env: str = Field(default="development")
    app_name: str = Field(default="AI Contract Explainer API")
    api_prefix: str = Field(default="/api")

    # MongoDB Atlas
    mongodb_uri: str = Field(default="")
    database_name: str = Field(default="contract_explainer")
    mongodb_timeout_ms: int = Field(default=5000, ge=1000, le=60000)

    # JWT
    jwt_secret: str = Field(default="")
    jwt_algorithm: str = Field(default="HS256")
    access_token_expire_minutes: int = Field(default=30, ge=1, le=1440)
    cookie_secure: bool = Field(default=False)

    # Encryption (AES-256-GCM; 32 bytes base64 or 64 hex chars)
    encryption_key: str = Field(default="")

    # CORS (comma-separated origins allowed)
    frontend_url: str = Field(default="http://localhost:5173")

    # External AI provider (used by Member 3's implementation)
    groq_api_key: str = Field(default="")
    ai_provider_class: str = Field(default="")

    # Uploads & Retention
    max_upload_size_mb: int = Field(default=10, ge=1, le=100)
    retention_hours: int = Field(default=24, ge=1, le=720)
    cleanup_interval_minutes: int = Field(default=60, ge=1, le=1440)
    cleanup_max_retries: int = Field(default=5, ge=1, le=20)
    enable_scheduler: bool = Field(default=True)

    # Rate limiting
    rate_limit_enabled: bool = Field(default=True)

    @field_validator("jwt_algorithm")
    @classmethod
    def validate_algorithm(cls, value: str) -> str:
        allowed = {"HS256", "HS384", "HS512"}
        upper = value.upper().strip()
        if upper not in allowed:
            raise ValueError(f"Unsupported JWT_ALGORITHM '{value}'. Use one of {sorted(allowed)}.")
        return upper

    @property
    def max_upload_size_bytes(self) -> int:
        return self.max_upload_size_mb * 1024 * 1024

    @property
    def allowed_origins(self) -> List[str]:
        origins = [
            origin.strip().rstrip("/")
            for origin in self.frontend_url.split(",")
            if origin.strip()
        ]
        # Reject wildcard origin when credentials are enabled
        return [origin for origin in origins if origin != "*"]

    @property
    def is_production(self) -> bool:
        return self.app_env.lower().strip() in {"production", "prod"}

    def decode_encryption_key(self) -> bytes:
        """Decode and validate the 32-byte AES-256 key from base64 or hex."""
        raw = self.encryption_key.strip()
        if not raw:
            raise ValueError(
                "ENCRYPTION_KEY is not configured. Generate a 32-byte key with: "
                "python -c \"import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())\""
            )

        # Try 64-character hex first
        if len(raw) == 64:
            try:
                key = bytes.fromhex(raw)
                if len(key) == 32:
                    return key
            except ValueError:
                pass

        # Try standard or URL-safe base64
        padded = raw + "=" * (-len(raw) % 4)
        for decoder in (base64.b64decode, base64.urlsafe_b64decode):
            try:
                key = decoder(padded)
                if len(key) == 32:
                    return key
            except (binascii.Error, ValueError):
                continue

        raise ValueError(
            "ENCRYPTION_KEY must decode to exactly 32 bytes (256 bits) "
            "using base64 or 64-character hexadecimal encoding."
        )

    def validate_security_settings(self) -> None:
        """Validate required secrets when running in production."""
        if not self.is_production:
            return
        missing = []
        if not self.mongodb_uri:
            missing.append("MONGODB_URI")
        if not self.jwt_secret or len(self.jwt_secret) < 32:
            missing.append("JWT_SECRET (minimum 32 characters)")
        try:
            self.decode_encryption_key()
        except ValueError:
            missing.append("ENCRYPTION_KEY (32-byte base64 or 64-char hex)")
        if not self.allowed_origins:
            missing.append("FRONTEND_URL")
        if missing:
            raise RuntimeError(
                "Missing or weak required production settings: " + ", ".join(missing)
            )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
