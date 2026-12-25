"""Authentication business logic: Argon2id hashing, JWT tokens, and revocation."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Tuple
from uuid import uuid4

import jwt
from argon2 import PasswordHasher, Type
from argon2.exceptions import InvalidHashError, VerifyMismatchError
from fastapi import HTTPException, status
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.config import get_settings
from app.database import collections
from app.models.document_models import build_user_doc, utc_now

# Argon2id configuration following OWASP guidance
_password_hasher = PasswordHasher(
    time_cost=3,
    memory_cost=65536,
    parallelism=4,
    hash_len=32,
    salt_len=16,
    type=Type.ID,
)


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    if not password:
        raise ValueError("Password cannot be empty.")
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against an Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, InvalidHashError, ValueError):
        return False


def _get_jwt_secret() -> str:
    secret = get_settings().jwt_secret.strip()
    if not secret:
        raise RuntimeError(
            "JWT_SECRET is not configured. Generate one with: "
            "python -c \"import secrets; print(secrets.token_urlsafe(48))\""
        )
    return secret


def create_access_token(user_id: str, email: str) -> Tuple[str, int, str, datetime]:
    """Create a signed JWT access token with a unique JTI for revocation."""
    settings = get_settings()
    now = utc_now()
    expires_delta = timedelta(minutes=settings.access_token_expire_minutes)
    expires_at = now + expires_delta
    jti = uuid4().hex

    payload = {
        "sub": user_id,
        "email": email,
        "jti": jti,
        "type": "access",
        "iat": int(now.timestamp()),
        "exp": int(expires_at.timestamp()),
    }
    token = jwt.encode(payload, _get_jwt_secret(), algorithm=settings.jwt_algorithm)
    return token, int(expires_delta.total_seconds()), jti, expires_at


def decode_access_token(token: str) -> Dict[str, Any]:
    """Verify signature, expiration, algorithm, and claims of an access token."""
    settings = get_settings()
    try:
        payload = jwt.decode(
            token,
            _get_jwt_secret(),
            algorithms=[settings.jwt_algorithm],
            options={"require": ["sub", "exp", "iat", "jti", "type"]},
        )
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has expired.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid authentication token.",
            headers={"WWW-Authenticate": "Bearer"},
        ) from exc

    if payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token type.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    return payload


def is_token_revoked(db: Database, jti: str) -> bool:
    return db[collections.REVOKED_TOKENS].find_one({"jti": jti}, {"_id": 1}) is not None


def revoke_token(db: Database, jti: str, user_id: str, exp_timestamp: int) -> None:
    """Persist a revoked token JTI until its natural expiration."""
    expires_at = datetime.fromtimestamp(exp_timestamp, tz=timezone.utc)
    try:
        db[collections.REVOKED_TOKENS].update_one(
            {"jti": jti},
            {
                "$setOnInsert": {
                    "jti": jti,
                    "user_id": user_id,
                    "revoked_at": utc_now(),
                    "expires_at": expires_at,
                }
            },
            upsert=True,
        )
    except DuplicateKeyError:
        pass


def serialize_user(user_doc: Dict[str, Any]) -> Dict[str, Any]:
    """Return safe public user fields (never exposes password_hash)."""
    return {
        "id": user_doc["user_id"],
        "name": user_doc["name"],
        "email": user_doc["email"],
        "preferred_language": user_doc.get("preferred_language", "en"),
        "created_at": user_doc.get("created_at"),
    }


def register_user(db: Database, *, name: str, email: str, password: str) -> Dict[str, Any]:
    """Create a new user account after checking for duplicate email."""
    normalized_email = email.strip().lower()
    existing = db[collections.USERS].find_one({"email": normalized_email}, {"_id": 1})
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        )

    password_hash = hash_password(password)
    user_doc = build_user_doc(name=name, email=normalized_email, password_hash=password_hash)

    try:
        db[collections.USERS].insert_one(user_doc)
    except DuplicateKeyError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email address already exists.",
        ) from exc

    return serialize_user(user_doc)


def authenticate_user(db: Database, *, email: str, password: str) -> Tuple[str, int, Dict[str, Any]]:
    """Verify credentials and issue a signed JWT access token."""
    normalized_email = email.strip().lower()
    user_doc = db[collections.USERS].find_one({"email": normalized_email})
    if not user_doc or not verify_password(password, user_doc.get("password_hash", "")):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="This account is inactive.",
        )

    # Transparently upgrade Argon2 parameters if defaults changed
    if _password_hasher.check_needs_rehash(user_doc["password_hash"]):
        db[collections.USERS].update_one(
            {"user_id": user_doc["user_id"]},
            {"$set": {"password_hash": hash_password(password), "updated_at": utc_now()}},
        )

    token, expires_in, _jti, _expires_at = create_access_token(
        user_id=user_doc["user_id"],
        email=user_doc["email"],
    )
    return token, expires_in, serialize_user(user_doc)
