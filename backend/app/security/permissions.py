"""User-level authorization and ownership verification helpers."""

from __future__ import annotations

from typing import Any, Dict

from fastapi import HTTPException, status
from pymongo.database import Database

from app.database import collections


def assert_document_owner(doc: Dict[str, Any], user_id: str) -> None:
    """Verify the authenticated user owns the target document.

    Raises 403 without exposing document metadata on mismatch.
    """
    owner_id = doc.get("user_id")
    if not owner_id or owner_id != user_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You do not have permission to access this document.",
        )


def get_owned_document_or_404(
    db: Database,
    document_id: str,
    user_id: str,
    *,
    allow_deletion_pending: bool = False,
) -> Dict[str, Any]:
    """Fetch a document by ID and enforce strict ownership by `user_id`."""
    doc = db[collections.DOCUMENTS].find_one({"document_id": document_id})
    if not doc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found.",
        )

    assert_document_owner(doc, user_id)

    if not allow_deletion_pending and doc.get("status") == "deletion_pending":
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document is no longer available and is being removed.",
        )

    return doc
