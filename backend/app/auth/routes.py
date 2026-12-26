"""Authentication routes: register, login, logout, and current-user profile."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pymongo.database import Database

from app.auth.dependencies import (
    ACCESS_COOKIE_NAME,
    get_current_token_payload,
    get_current_user,
)
from app.auth.service import (
    authenticate_user,
    register_user,
    revoke_token,
    serialize_user,
)
from app.config import get_settings
from app.database import collections
from app.database.mongodb import get_db
from app.models.document_models import utc_now
from app.schemas.auth import (
    LanguagePreferenceRequest,
    LoginRequest,
    MessageResponse,
    RegisterRequest,
    RegisterResponse,
    TokenResponse,
    UserPublic,
    validate_strong_password,
)
from app.security.limiter import limiter

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/register",
    response_model=RegisterResponse,
    status_code=status.HTTP_201_CREATED,
)
@limiter.limit("10/minute")
def register(
    request: Request,
    payload: RegisterRequest,
    db: Database = Depends(get_db),
) -> RegisterResponse:
    """Register a new user account with Argon2id password hashing."""
    try:
        validate_strong_password(payload.password)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(exc),
        ) from exc

    user = register_user(
        db,
        name=payload.name,
        email=payload.email,
        password=payload.password,
    )
    return RegisterResponse(
        user=UserPublic(**user),
        message="Account created successfully. Please sign in to continue.",
    )


@router.post("/login", response_model=TokenResponse)
@limiter.limit("15/minute")
def login(
    request: Request,
    response: Response,
    payload: LoginRequest,
    db: Database = Depends(get_db),
) -> TokenResponse:
    """Authenticate user credentials and issue a signed JWT access token."""
    token, expires_in, user = authenticate_user(
        db,
        email=payload.email,
        password=payload.password,
    )
    settings = get_settings()
    response.set_cookie(
        key=ACCESS_COOKIE_NAME,
        value=token,
        httponly=True,
        secure=settings.cookie_secure or settings.is_production,
        samesite="lax",
        max_age=expires_in,
        path="/",
    )
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in,
        user=UserPublic(**user),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    response: Response,
    token_payload: Dict[str, Any] = Depends(get_current_token_payload),
    db: Database = Depends(get_db),
) -> MessageResponse:
    """Revoke the active JWT token (JTI blacklist) and clear the session cookie."""
    revoke_token(
        db,
        jti=token_payload["jti"],
        user_id=token_payload["sub"],
        exp_timestamp=int(token_payload["exp"]),
    )
    response.delete_cookie(key=ACCESS_COOKIE_NAME, path="/")
    return MessageResponse(message="Signed out and token revoked successfully.")


@router.get("/me", response_model=UserPublic)
def get_me(current_user: Dict[str, Any] = Depends(get_current_user)) -> UserPublic:
    """Return the verified current user profile."""
    return UserPublic(**serialize_user(current_user))


@router.patch("/language", response_model=UserPublic)
def update_preferred_language(
    payload: LanguagePreferenceRequest,
    current_user: Dict[str, Any] = Depends(get_current_user),
    db: Database = Depends(get_db),
) -> UserPublic:
    """Persist the authenticated user's preferred UI & AI language in MongoDB."""
    db[collections.USERS].update_one(
        {"user_id": current_user["user_id"]},
        {"$set": {"preferred_language": payload.preferred_language, "updated_at": utc_now()}},
    )
    updated = dict(current_user)
    updated["preferred_language"] = payload.preferred_language
    return UserPublic(**serialize_user(updated))
