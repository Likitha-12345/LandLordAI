"""FastAPI authentication dependencies verifying JWT identity and revocation."""

from __future__ import annotations

from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pymongo.database import Database

from app.auth.service import decode_access_token, is_token_revoked
from app.database import collections
from app.database.mongodb import get_db

_bearer_scheme = HTTPBearer(auto_error=False)
ACCESS_COOKIE_NAME = "access_token"


def extract_bearer_or_cookie_token(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(_bearer_scheme),
) -> str:
    """Extract JWT from Authorization Bearer header or HttpOnly cookie."""
    if credentials and credentials.scheme.lower() == "bearer" and credentials.credentials:
        return credentials.credentials.strip()

    cookie_token = request.cookies.get(ACCESS_COOKIE_NAME)
    if cookie_token:
        return cookie_token.strip()

    raise HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Authentication required.",
        headers={"WWW-Authenticate": "Bearer"},
    )


def get_current_token_payload(
    token: str = Depends(extract_bearer_or_cookie_token),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Decode and verify JWT, ensuring it has not been revoked."""
    payload = decode_access_token(token)
    if is_token_revoked(db, payload["jti"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication token has been revoked. Please log in again.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return payload


def get_current_user(
    payload: Dict[str, Any] = Depends(get_current_token_payload),
    db: Database = Depends(get_db),
) -> Dict[str, Any]:
    """Resolve authenticated user record from verified JWT identity only."""
    user_id = payload.get("sub")
    user_doc = db[collections.USERS].find_one(
        {"user_id": user_id},
        {"password_hash": 0, "_id": 0},
    )
    if not user_doc or not user_doc.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authenticated user account not found or inactive.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user_doc
