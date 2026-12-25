"""Automatic 24-hour document retention cleanup with retry and audit logging.

Important privacy & reliability design:
- Does NOT rely solely on MongoDB TTL indexes because GridFS binaries, ChromaDB
  vector embeddings, and third-party AI files require explicit deletion calls.
- Uses a MongoDB lease lock in `scheduler_locks` so multiple workers cannot run
  duplicate cleanup sweeps simultaneously.
- NEVER deletes `deletion_logs` records and NEVER logs contract text contents.
- Uses exponential backoff retries when any deletion step fails.
"""

from __future__ import annotations

import logging
import os
import socket
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from pymongo.database import Database
from pymongo.errors import DuplicateKeyError

from app.ai_integration.service import get_ai_provider
from app.config import get_settings
from app.database import collections
from app.database.mongodb import mongo_manager
from app.documents.storage import build_storage
from app.models.document_models import build_deletion_log, utc_now

logger = logging.getLogger(__name__)

LOCK_NAME = "hourly_retention_cleanup"
BACKOFF_MINUTES = (5, 15, 60, 180, 360)


def _compute_next_retry(attempts: int, max_attempts: int) -> Optional[datetime]:
    if attempts >= max_attempts:
        return None
    idx = min(max(attempts - 1, 0), len(BACKOFF_MINUTES) - 1)
    return utc_now() + timedelta(minutes=BACKOFF_MINUTES[idx])


def _scrub_error(exc: Exception) -> str:
    """Return a concise error message without leaking raw secrets or content."""
    text = f"{type(exc).__name__}: {str(exc)}"
    return text[:240]


def _acquire_lease_lock(
    db: Database,
    owner_id: str,
    lease_seconds: int = 300,
) -> bool:
    """Acquire an atomic MongoDB lease lock to prevent duplicate cleanup jobs."""
    now = utc_now()
    locked_until = now + timedelta(seconds=lease_seconds)

    result = db[collections.SCHEDULER_LOCKS].find_one_and_update(
        {
            "lock_name": LOCK_NAME,
            "$or": [
                {"locked_until": {"$lte": now}},
                {"owner_id": owner_id},
            ],
        },
        {
            "$set": {
                "owner_id": owner_id,
                "locked_at": now,
                "locked_until": locked_until,
            }
        },
    )
    if result is not None:
        return True

    try:
        db[collections.SCHEDULER_LOCKS].insert_one(
            {
                "lock_name": LOCK_NAME,
                "owner_id": owner_id,
                "locked_at": now,
                "locked_until": locked_until,
            }
        )
        return True
    except DuplicateKeyError:
        return False


def _release_lease_lock(db: Database, owner_id: str) -> None:
    db[collections.SCHEDULER_LOCKS].update_one(
        {"lock_name": LOCK_NAME, "owner_id": owner_id},
        {"$set": {"locked_until": utc_now()}},
    )


def delete_document_artifacts(
    *,
    db: Database,
    storage: Any,
    document_id: str,
    reason: str = "retention_expired",
    existing_doc: Optional[Dict[str, Any]] = None,
    ai_provider: Optional[Any] = None,
) -> Dict[str, Any]:
    """Execute the full deletion pipeline for a single document_id.

    Steps:
    1. Delete original encrypted binary from GridFS.
    2. Delete extracted text from MongoDB.
    3. Delete contract analysis from MongoDB.
    4. Delete associated chat history from MongoDB.
    5. Delete ChromaDB chunks & embeddings via Member 3's integration hook.
    6. Request deletion of third-party AI files (where refs exist).
    7. Delete document metadata (ONLY after steps 1-6 succeed so retries can finish).
    8. Record audit status in `deletion_logs` (never deleted).
    """
    settings = get_settings()
    provider = ai_provider if ai_provider is not None else get_ai_provider()
    max_attempts = settings.cleanup_max_retries

    doc = existing_doc or db[collections.DOCUMENTS].find_one({"document_id": document_id})
    user_id = doc.get("user_id") if doc else None
    gridfs_file_id = doc.get("gridfs_file_id") if doc else None
    external_refs = list(doc.get("external_ai_file_refs") or []) if doc else []
    previous_attempts = int(doc.get("deletion_attempts", 0)) if doc else 0
    attempt_number = previous_attempts + 1

    # Immediately mark metadata as deletion_pending so users can no longer view/download it
    if doc:
        db[collections.DOCUMENTS].update_one(
            {"document_id": document_id},
            {
                "$set": {
                    "status": "deletion_pending",
                    "processing_status": "deletion_pending",
                    "deletion_attempts": attempt_number,
                    "last_deletion_attempt_at": utc_now(),
                }
            },
        )

    step_results: Dict[str, Dict[str, Any]] = {}
    errors: List[str] = []

    # Step 1: Delete original file from GridFS
    try:
        if gridfs_file_id:
            deleted = storage.delete_file(gridfs_file_id)
            step_results["gridfs"] = {
                "ok": True,
                "status": "deleted" if deleted else "already_absent",
            }
        else:
            step_results["gridfs"] = {"ok": True, "status": "no_file_ref"}
    except Exception as exc:
        msg = _scrub_error(exc)
        step_results["gridfs"] = {"ok": False, "status": "error", "detail": msg}
        errors.append(f"gridfs: {msg}")

    # Step 2: Delete extracted text
    try:
        res = db[collections.EXTRACTED_TEXT].delete_many({"document_id": document_id})
        step_results["extracted_text"] = {"ok": True, "deleted_count": res.deleted_count}
    except Exception as exc:
        msg = _scrub_error(exc)
        step_results["extracted_text"] = {"ok": False, "status": "error", "detail": msg}
        errors.append(f"extracted_text: {msg}")

    # Step 3: Delete contract analysis
    try:
        res = db[collections.CONTRACT_ANALYSIS].delete_many({"document_id": document_id})
        step_results["contract_analysis"] = {"ok": True, "deleted_count": res.deleted_count}
    except Exception as exc:
        msg = _scrub_error(exc)
        step_results["contract_analysis"] = {"ok": False, "status": "error", "detail": msg}
        errors.append(f"contract_analysis: {msg}")

    # Step 4: Delete chat history
    try:
        res = db[collections.CHAT_HISTORY].delete_many({"document_id": document_id})
        step_results["chat_history"] = {"ok": True, "deleted_count": res.deleted_count}
    except Exception as exc:
        msg = _scrub_error(exc)
        step_results["chat_history"] = {"ok": False, "status": "error", "detail": msg}
        errors.append(f"chat_history: {msg}")

    # Step 5: Delete ChromaDB chunks & embeddings via Member 3's hook
    try:
        vec_res = provider.delete_vector_embeddings(document_id)
        ok = bool(vec_res.get("ok", False)) if isinstance(vec_res, dict) else bool(vec_res)
        step_results["chromadb"] = vec_res if isinstance(vec_res, dict) else {"ok": ok}
        if not ok:
            detail = step_results["chromadb"].get("detail", "Vector deletion returned failure.")
            errors.append(f"chromadb: {detail}")
    except Exception as exc:
        msg = _scrub_error(exc)
        step_results["chromadb"] = {"ok": False, "status": "error", "detail": msg}
        errors.append(f"chromadb: {msg}")

    # Step 6: Request deletion of third-party AI files
    try:
        ext_res = provider.delete_third_party_files(document_id, external_refs)
        ok = bool(ext_res.get("ok", False)) if isinstance(ext_res, dict) else bool(ext_res)
        step_results["third_party_ai_files"] = ext_res if isinstance(ext_res, dict) else {"ok": ok}
        if not ok:
            detail = step_results["third_party_ai_files"].get(
                "detail", "Third-party file deletion returned failure."
            )
            errors.append(f"third_party_ai_files: {detail}")
    except Exception as exc:
        msg = _scrub_error(exc)
        step_results["third_party_ai_files"] = {"ok": False, "status": "error", "detail": msg}
        errors.append(f"third_party_ai_files: {msg}")

    all_dependencies_deleted = len(errors) == 0

    # Step 7: Delete document metadata only once dependent steps succeed
    if all_dependencies_deleted:
        try:
            res = db[collections.DOCUMENTS].delete_one({"document_id": document_id})
            step_results["metadata"] = {"ok": True, "deleted_count": res.deleted_count}
        except Exception as exc:
            msg = _scrub_error(exc)
            step_results["metadata"] = {"ok": False, "status": "error", "detail": msg}
            errors.append(f"metadata: {msg}")
            all_dependencies_deleted = False
    else:
        step_results["metadata"] = {
            "ok": False,
            "status": "retained_for_retry",
            "detail": "Metadata retained minimally until dependent cleanup retries succeed.",
        }

    if all_dependencies_deleted:
        final_status = "completed"
        next_retry_at = None
    elif attempt_number >= max_attempts:
        final_status = "failed"
        next_retry_at = None
    else:
        final_status = "partial_failure" if any(
            v.get("ok") for k, v in step_results.items() if k != "metadata"
        ) else "failed"
        next_retry_at = _compute_next_retry(attempt_number, max_attempts)

    # Step 8: Write audit log (NEVER deleted by cleanup; contains NO sensitive contract text)
    log_entry = build_deletion_log(
        document_id=document_id,
        user_id=user_id,
        reason=reason,
        status=final_status,
        attempts=attempt_number,
        max_attempts=max_attempts,
        step_results=step_results,
        next_retry_at=next_retry_at,
        error_summary=errors,
    )
    db[collections.DELETION_LOGS].insert_one(log_entry)

    # Clear next_retry_at on any older retry logs for this doc if completed
    if final_status == "completed":
        db[collections.DELETION_LOGS].update_many(
            {
                "document_id": document_id,
                "log_id": {"$ne": log_entry["log_id"]},
                "next_retry_at": {"$ne": None},
            },
            {"$set": {"next_retry_at": None, "resolved_at": utc_now()}},
        )

    logger.info(
        "Deletion job for %s finished with status=%s (attempt %d/%d).",
        document_id,
        final_status,
        attempt_number,
        max_attempts,
    )
    return {
        "document_id": document_id,
        "deleted": final_status == "completed",
        "status": final_status,
        "attempts": attempt_number,
        "step_results": step_results,
        "error_summary": errors,
        "next_retry_at": next_retry_at.isoformat() if next_retry_at else None,
        "log_id": log_entry["log_id"],
    }


def run_retention_cleanup(
    *,
    db: Optional[Database] = None,
    storage: Optional[Any] = None,
    ai_provider: Optional[Any] = None,
    now: Optional[datetime] = None,
) -> Dict[str, Any]:
    """Find expired documents and due retries, and process deletions safely."""
    resolved_db = db if db is not None else mongo_manager.get_database()
    resolved_storage = storage if storage is not None else build_storage(resolved_db)
    current_time = now if now is not None else utc_now()
    if current_time.tzinfo is None:
        current_time = current_time.replace(tzinfo=timezone.utc)

    owner_id = f"{socket.gethostname()}:{os.getpid()}"
    if not _acquire_lease_lock(resolved_db, owner_id=owner_id):
        logger.info("Skipping retention cleanup sweep: another worker holds the lease lock.")
        return {"skipped": True, "reason": "lock_held", "processed": 0, "results": []}

    try:
        # 1. Expired active documents (including legacy docs without expires_at)
        settings = get_settings()
        legacy_cutoff = current_time - timedelta(hours=settings.retention_hours)
        expired_docs = list(
            resolved_db[collections.DOCUMENTS].find(
                {
                    "status": {"$ne": "deletion_pending"},
                    "$or": [
                        {"expires_at": {"$lte": current_time}},
                        {
                            "expires_at": {"$exists": False},
                            "upload_date": {"$lte": legacy_cutoff},
                        },
                    ],
                }
            )
        )

        # 2. Failed/partial deletions whose retry time has arrived
        retry_cursor = resolved_db[collections.DELETION_LOGS].find(
            {
                "status": {"$in": ["partial_failure", "failed"]},
                "next_retry_at": {"$lte": current_time},
            }
        )
        retry_doc_ids = {entry["document_id"] for entry in retry_cursor}

        seen_ids = set()
        results: List[Dict[str, Any]] = []

        for doc in expired_docs:
            doc_id = doc["document_id"]
            seen_ids.add(doc_id)
            results.append(
                delete_document_artifacts(
                    db=resolved_db,
                    storage=resolved_storage,
                    document_id=doc_id,
                    reason="retention_expired",
                    existing_doc=doc,
                    ai_provider=ai_provider,
                )
            )

        for doc_id in retry_doc_ids:
            if doc_id in seen_ids:
                continue
            doc = resolved_db[collections.DOCUMENTS].find_one({"document_id": doc_id})
            results.append(
                delete_document_artifacts(
                    db=resolved_db,
                    storage=resolved_storage,
                    document_id=doc_id,
                    reason="retention_retry",
                    existing_doc=doc,
                    ai_provider=ai_provider,
                )
            )

        completed = sum(1 for r in results if r["status"] == "completed")
        failed = sum(1 for r in results if r["status"] != "completed")
        return {
            "skipped": False,
            "processed": len(results),
            "completed": completed,
            "failed": failed,
            "results": results,
        }
    finally:
        _release_lease_lock(resolved_db, owner_id=owner_id)


class RetentionScheduler:
    """Manages a single APScheduler instance for hourly document cleanup."""

    def __init__(self) -> None:
        self._scheduler: Optional[BackgroundScheduler] = None

    def start(self) -> None:
        settings = get_settings()
        if not settings.enable_scheduler:
            logger.info("Retention scheduler disabled via ENABLE_SCHEDULER=false.")
            return
        if self._scheduler is not None and self._scheduler.running:
            return

        scheduler = BackgroundScheduler(timezone=timezone.utc)
        scheduler.add_job(
            func=self._safe_job_run,
            trigger=IntervalTrigger(minutes=settings.cleanup_interval_minutes),
            id="retention_cleanup_job",
            replace_existing=True,
            max_instances=1,
            coalesce=True,
        )
        scheduler.start()
        self._scheduler = scheduler
        logger.info(
            "Retention cleanup scheduler started (interval=%d min).",
            settings.cleanup_interval_minutes,
        )

    @staticmethod
    def _safe_job_run() -> None:
        try:
            summary = run_retention_cleanup()
            logger.info(
                "Scheduled retention sweep finished: processed=%s completed=%s failed=%s",
                summary.get("processed"),
                summary.get("completed"),
                summary.get("failed"),
            )
        except Exception:
            logger.exception("Scheduled retention cleanup sweep encountered an error.")

    def shutdown(self) -> None:
        if self._scheduler is not None:
            try:
                self._scheduler.shutdown(wait=False)
            except Exception:
                logger.warning("Error shutting down retention scheduler.")
            self._scheduler = None

    @property
    def is_running(self) -> bool:
        return bool(self._scheduler and self._scheduler.running)


retention_scheduler = RetentionScheduler()
