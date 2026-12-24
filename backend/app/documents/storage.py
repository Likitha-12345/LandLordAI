"""MongoDB GridFS storage abstraction for encrypted contract binaries."""

from __future__ import annotations

import io
from typing import Any, Callable, Dict, Optional

from bson import ObjectId
from bson.errors import InvalidId
from fastapi import Depends
from gridfs import GridFSBucket
from gridfs.errors import NoFile
from pymongo.database import Database

from app.database.mongodb import get_db

DEFAULT_BUCKET_NAME = "contract_files"


class StorageNotFoundError(FileNotFoundError):
    """Raised when a GridFS file ID cannot be found."""


class GridFSStorage:
    """Thin wrapper over MongoDB GridFSBucket for storing encrypted files."""

    def __init__(self, db: Database, bucket_name: str = DEFAULT_BUCKET_NAME) -> None:
        self._bucket = GridFSBucket(db, bucket_name=bucket_name)

    def upload_bytes(
        self,
        *,
        filename: str,
        data: bytes,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        file_id = self._bucket.upload_from_stream(
            filename,
            io.BytesIO(data),
            metadata=metadata or {},
        )
        return str(file_id)

    def download_bytes(self, file_id: str) -> bytes:
        oid = self._parse_object_id(file_id)
        buf = io.BytesIO()
        try:
            self._bucket.download_to_stream(oid, buf)
        except NoFile as exc:
            raise StorageNotFoundError(f"Stored file '{file_id}' was not found.") from exc
        return buf.getvalue()

    def exists(self, file_id: str) -> bool:
        oid = self._parse_object_id(file_id, raise_on_invalid=False)
        if oid is None:
            return False
        cursor = self._bucket.find({"_id": oid}, limit=1)
        return len(list(cursor)) > 0

    def delete_file(self, file_id: str) -> bool:
        """Delete a file from GridFS. Returns True if deleted, False if already absent."""
        oid = self._parse_object_id(file_id, raise_on_invalid=False)
        if oid is None:
            return False
        try:
            self._bucket.delete(oid)
            return True
        except NoFile:
            return False

    @staticmethod
    def _parse_object_id(file_id: str, raise_on_invalid: bool = True) -> Optional[ObjectId]:
        try:
            return ObjectId(str(file_id))
        except (InvalidId, TypeError) as exc:
            if raise_on_invalid:
                raise StorageNotFoundError(f"Invalid stored file identifier '{file_id}'.") from exc
            return None


_storage_override: Optional[Callable[[Database], Any]] = None


def set_storage_factory(factory: Optional[Callable[[Database], Any]]) -> None:
    """Override the storage backend factory (used in automated tests)."""
    global _storage_override
    _storage_override = factory


def build_storage(db: Optional[Database] = None) -> Any:
    """Return the active GridFS storage instance for direct Python callers."""
    resolved_db = db if db is not None else get_db()
    if _storage_override is not None:
        return _storage_override(resolved_db)
    return GridFSStorage(resolved_db)


def get_storage(db: Database = Depends(get_db)) -> Any:
    """FastAPI dependency returning the active GridFS storage instance."""
    return build_storage(db)
