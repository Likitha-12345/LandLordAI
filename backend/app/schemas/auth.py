"""Pydantic schemas for authentication endpoints with strict email and password validation."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

_STRICT_EMAIL_RE = re.compile(
    r"^[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?(?:\.[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?)+$"
)
_MAX_EMAIL_LENGTH = 254


def validate_strict_email(raw_email: str) -> str:
    """Validate and normalize an email address strictly without discarding uncommon domains."""
    if raw_email is None:
        raise ValueError("Email address is required.")
    cleaned = str(raw_email).strip()
    if not cleaned:
        raise ValueError("Email address cannot be empty.")
    if len(cleaned) > _MAX_EMAIL_LENGTH:
        raise ValueError(f"Email address cannot exceed {_MAX_EMAIL_LENGTH} characters.")
    if any(ch.isspace() for ch in cleaned):
        raise ValueError("Email address cannot contain whitespace.")
    if cleaned.count("@") != 1:
        raise ValueError("Email address must contain exactly one '@' symbol.")
    if ".." in cleaned:
        raise ValueError("Email address contains consecutive dots.")
    if not _STRICT_EMAIL_RE.match(cleaned):
        raise ValueError("Please enter a valid email address with a local part and domain.")
    local, domain = cleaned.split("@", 1)
    if len(local) > 64 or local.startswith(".") or local.endswith("."):
        raise ValueError("Invalid email local part.")
    if "." not in domain or domain.startswith(".") or domain.endswith("."):
        raise ValueError("Email domain must include a valid domain suffix.")
    return cleaned.lower()


def validate_strong_password(password: str) -> str:
    """Enforce strong password rules without trimming or altering the user's password."""
    if not password:
        raise ValueError("Password is required.")
    if len(password) < 12:
        raise ValueError("Password must be at least 12 characters long.")
    if len(password) > 128:
        raise ValueError("Password cannot exceed 128 characters.")
    if any(ch.isspace() for ch in password):
        raise ValueError("Password cannot contain whitespace.")
    if password.isdigit():
        raise ValueError("Password cannot be entirely numeric.")
    if password.isalpha():
        raise ValueError("Password cannot be entirely alphabetic.")

    errors = []
    if not any(ch.isupper() for ch in password):
        errors.append("one uppercase letter")
    if not any(ch.islower() for ch in password):
        errors.append("one lowercase letter")
    if not any(ch.isdigit() for ch in password):
        errors.append("one numeric digit")
    if not any(not ch.isalnum() for ch in password):
        errors.append("one special character")

    if errors:
        raise ValueError("Password must include at least " + ", ".join(errors) + ".")
    return password


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    name: str = Field(..., min_length=2, max_length=120)
    email: str = Field(..., max_length=_MAX_EMAIL_LENGTH)
    password: str = Field(..., max_length=128)

    @field_validator("name")
    @classmethod
    def strip_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2:
            raise ValueError("Name must contain at least 2 non-whitespace characters.")
        return cleaned

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_strict_email(value)

    @field_validator("password")
    @classmethod
    def check_password(cls, value: str) -> str:
        return validate_strong_password(value)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    email: str = Field(..., max_length=_MAX_EMAIL_LENGTH)
    # Do NOT enforce the new 12-char registration policy on login so legacy accounts keep working
    password: str = Field(..., min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def check_email(cls, value: str) -> str:
        return validate_strict_email(value)


class UserPublic(BaseModel):
    id: str
    name: str
    email: EmailStr
    preferred_language: str = "en"
    created_at: Optional[datetime] = None


class LanguagePreferenceRequest(BaseModel):
    model_config = ConfigDict(extra="ignore")

    preferred_language: str = Field(..., min_length=2, max_length=16)

    @field_validator("preferred_language")
    @classmethod
    def validate_lang(cls, value: str) -> str:
        code = (value or "").strip().lower().split("-")[0]
        allowed = {"en", "te", "hi", "ta", "kn", "ml"}
        if code not in allowed:
            raise ValueError(f"Unsupported language '{value}'. Choose from: {', '.join(sorted(allowed))}.")
        return code


class RegisterResponse(BaseModel):
    user: UserPublic
    message: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublic


class MessageResponse(BaseModel):
    message: str
