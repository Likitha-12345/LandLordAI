"""Collection name constants and index initialization for MongoDB Atlas."""

from __future__ import annotations

import logging

from pymongo import ASCENDING, DESCENDING, IndexModel
from pymongo.database import Database

logger = logging.getLogger(__name__)

USERS = "users"
REVOKED_TOKENS = "revoked_tokens"
DOCUMENTS = "documents"
EXTRACTED_TEXT = "extracted_text"
CONTRACT_ANALYSIS = "contract_analysis"
CHAT_HISTORY = "chat_history"
CHAT_CONVERSATIONS = "chat_conversations"
DELETION_LOGS = "deletion_logs"
SCHEDULER_LOCKS = "scheduler_locks"

REQUIRED_COLLECTIONS = (
    USERS,
    REVOKED_TOKENS,
    DOCUMENTS,
    EXTRACTED_TEXT,
    CONTRACT_ANALYSIS,
    CHAT_HISTORY,
    CHAT_CONVERSATIONS,
    DELETION_LOGS,
    SCHEDULER_LOCKS,
)


def ensure_indexes(db: Database) -> None:
    """Create indexes idempotently across all required MongoDB collections.

    Note:
    - We intentionally do NOT rely on MongoDB TTL indexes for contract deletion
      because GridFS binary files, ChromaDB vectors, and third-party AI files
      cannot be deleted by a MongoDB TTL monitor. APScheduler handles full deletion.
    - `deletion_logs` intentionally has NO TTL index so deletion audit records
      are preserved even after contract artifacts are purged.
    """
    db[USERS].create_indexes(
        [
            IndexModel([("user_id", ASCENDING)], unique=True, name="uniq_user_id"),
            IndexModel([("email", ASCENDING)], unique=True, name="uniq_email"),
        ]
    )

    db[REVOKED_TOKENS].create_indexes(
        [
            IndexModel([("jti", ASCENDING)], unique=True, name="uniq_jti"),
            IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0, name="ttl_revoked_jti"),
        ]
    )

    db[DOCUMENTS].create_indexes(
        [
            IndexModel([("document_id", ASCENDING)], unique=True, name="uniq_document_id"),
            IndexModel([("user_id", ASCENDING)], name="idx_documents_user_id"),
            IndexModel([("expires_at", ASCENDING)], name="idx_documents_expires_at"),
            IndexModel(
                [("user_id", ASCENDING), ("upload_date", DESCENDING)],
                name="idx_documents_user_upload_desc",
            ),
            IndexModel([("status", ASCENDING)], name="idx_documents_status"),
        ]
    )

    db[EXTRACTED_TEXT].create_indexes(
        [
            IndexModel([("document_id", ASCENDING)], unique=True, name="uniq_extracted_doc_id"),
            IndexModel([("user_id", ASCENDING)], name="idx_extracted_user_id"),
        ]
    )

    db[CONTRACT_ANALYSIS].create_indexes(
        [
            IndexModel([("document_id", ASCENDING)], unique=True, name="uniq_analysis_doc_id"),
            IndexModel([("user_id", ASCENDING)], name="idx_analysis_user_id"),
        ]
    )

    db[CHAT_HISTORY].create_indexes(
        [
            IndexModel([("document_id", ASCENDING)], name="idx_chat_doc_id"),
            IndexModel(
                [("document_id", ASCENDING), ("user_id", ASCENDING), ("created_at", ASCENDING)],
                name="idx_chat_doc_user_time",
            ),
            IndexModel(
                [("conversation_id", ASCENDING), ("created_at", ASCENDING)],
                name="idx_chat_conv_time",
            ),
        ]
    )

    db[CHAT_CONVERSATIONS].create_indexes(
        [
            IndexModel(
                [("user_id", ASCENDING), ("conversation_id", ASCENDING)],
                unique=True,
                name="uniq_conv_user_id",
            ),
            IndexModel(
                [("user_id", ASCENDING), ("updated_at", DESCENDING)],
                name="idx_conv_user_updated_desc",
            ),
        ]
    )

    db[DELETION_LOGS].create_indexes(
        [
            IndexModel([("document_id", ASCENDING)], name="idx_deletion_doc_id"),
            IndexModel([("status", ASCENDING)], name="idx_deletion_status"),
            IndexModel([("next_retry_at", ASCENDING)], name="idx_deletion_next_retry"),
            IndexModel([("deleted_at", DESCENDING)], name="idx_deletion_deleted_at"),
        ]
    )

    db[SCHEDULER_LOCKS].create_indexes(
        [
            IndexModel([("lock_name", ASCENDING)], unique=True, name="uniq_lock_name"),
        ]
    )

    logger.info("MongoDB indexes ensured for %d collections.", len(REQUIRED_COLLECTIONS))
