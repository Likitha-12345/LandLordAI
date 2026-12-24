"""MongoDB Atlas client lifecycle management and FastAPI dependencies."""

from __future__ import annotations

import logging
from typing import Optional

from pymongo import MongoClient
from pymongo.database import Database
from pymongo.errors import PyMongoError

from app.config import get_settings
from app.database.collections import ensure_indexes

logger = logging.getLogger(__name__)


class MongoManager:
    """Manages a single shared PyMongo client and database reference."""

    def __init__(self) -> None:
        self._client: Optional[MongoClient] = None
        self._db: Optional[Database] = None

    def connect(self, uri: Optional[str] = None, db_name: Optional[str] = None) -> Database:
        settings = get_settings()
        target_uri = (uri if uri is not None else settings.mongodb_uri).strip()
        target_db = (db_name if db_name is not None else settings.database_name).strip()

        if not target_uri:
            raise RuntimeError(
                "MONGODB_URI is not configured. Set it in your environment or backend/.env file."
            )

        if self._client is not None and self._db is not None:
            return self._db

        kwargs = {
            "serverSelectionTimeoutMS": settings.mongodb_timeout_ms,
            "connectTimeoutMS": settings.mongodb_timeout_ms,
            "socketTimeoutMS": max(settings.mongodb_timeout_ms, 15000),
            "tz_aware": True,
        }
        # Explicit TLS for Atlas SRV connections
        if target_uri.startswith("mongodb+srv://"):
            kwargs["tls"] = True

        self._client = MongoClient(target_uri, **kwargs)
        self._db = self._client[target_db]

        # Fail fast if credentials/network are invalid during startup checks
        self._client.admin.command("ping")
        ensure_indexes(self._db)
        logger.info("Connected to MongoDB database '%s'.", target_db)
        return self._db

    def set_database_override(self, db: Database, client: Optional[MongoClient] = None) -> None:
        """Override the active database (used by automated tests)."""
        self._db = db
        self._client = client

    def get_database(self) -> Database:
        if self._db is None:
            return self.connect()
        return self._db

    def ping(self) -> bool:
        if self._db is None:
            return False
        try:
            self._db.command("ping")
            return True
        except PyMongoError:
            return False

    def close(self) -> None:
        if self._client is not None:
            try:
                self._client.close()
            except Exception:
                logger.warning("Error while closing MongoDB client.")
        self._client = None
        self._db = None


mongo_manager = MongoManager()


def get_db() -> Database:
    """FastAPI dependency returning the active PyMongo Database."""
    return mongo_manager.get_database()
