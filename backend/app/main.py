"""FastAPI application entrypoint for AI Contract & Agreement Explainer backend."""

from __future__ import annotations

import logging
import os
from contextlib import asynccontextmanager
from typing import Any, Dict

os.environ.setdefault("KMP_DUPLICATE_LIB_OK", "TRUE")

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError
from slowapi import _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.middleware import SlowAPIMiddleware

from app.ai.routes import chat_router as universal_chat_router
from app.ai.routes import multilingual_analysis_router, speech_router, voice_router
from app.ai_integration.routes import router as ai_router
from app.auth.routes import router as auth_router
from app.config import get_settings
from app.database.mongodb import mongo_manager
from app.documents.routes import router as documents_router
from app.reports.routes import router as reports_router
from app.retention.cleanup import retention_scheduler
from app.security.limiter import limiter

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    settings.validate_security_settings()

    if settings.mongodb_uri:
        try:
            mongo_manager.connect()
        except Exception:
            # Allow startup in environments where DB comes up shortly after boot,
            # while clearly reporting degraded status on /api/health.
            logger.exception("MongoDB connection failed during startup.")
    else:
        logger.warning("MONGODB_URI not set; database operations require configuration.")

    if settings.enable_scheduler and settings.mongodb_uri:
        retention_scheduler.start()

    try:
        yield
    finally:
        retention_scheduler.shutdown()
        mongo_manager.close()


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "Secure backend API for the AI-Powered Contract and Agreement Explainer. "
            "Provides Argon2id + JWT auth, AES-256-GCM encrypted GridFS storage, "
            "AI/RAG integration hooks, report downloads, and 24-hour retention cleanup."
        ),
        lifespan=lifespan,
    )

    # Rate limiting
    app.state.limiter = limiter
    app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)
    app.add_middleware(SlowAPIMiddleware)

    # Strict CORS configuration (no wildcard origins with credentials)
    origins = settings.allowed_origins
    if origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=origins,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
            allow_headers=["Authorization", "Content-Type", "Accept"],
            expose_headers=["Content-Disposition"],
        )

    # Security response headers
    @app.middleware("http")
    async def add_security_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault(
            "Permissions-Policy",
            "geolocation=(), microphone=(), camera=()",
        )
        if settings.is_production:
            response.headers.setdefault(
                "Strict-Transport-Security",
                "max-age=31536000; includeSubDomains",
            )
        return response

    # Safe exception handlers (never expose secrets, URIs, or tracebacks)
    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        safe_errors = [
            {
                "loc": list(err.get("loc", [])),
                "msg": str(err.get("msg", "Invalid input.")),
                "type": str(err.get("type", "validation_error")),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            content={"detail": safe_errors},
        )

    @app.exception_handler(PyMongoError)
    async def mongo_exception_handler(request: Request, exc: PyMongoError):
        logger.error("Database operation failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            content={"detail": "Database service is temporarily unavailable."},
        )

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception):
        if isinstance(exc, HTTPException):
            return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})
        logger.exception("Unhandled server error: %s", type(exc).__name__)
        return JSONResponse(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            content={"detail": "An internal server error occurred."},
        )

    # Register API routers (universal_chat_router BEFORE ai_router so static /chat/* paths match first)
    prefix = settings.api_prefix.rstrip("/")
    app.include_router(auth_router, prefix=prefix)
    app.include_router(documents_router, prefix=prefix)
    app.include_router(universal_chat_router, prefix=prefix)
    app.include_router(multilingual_analysis_router, prefix=prefix)
    app.include_router(voice_router, prefix=prefix)
    app.include_router(speech_router, prefix=prefix)
    app.include_router(ai_router, prefix=prefix)
    app.include_router(reports_router, prefix=prefix)

    @app.get("/", tags=["Health"])
    def root() -> Dict[str, Any]:
        return {
            "service": settings.app_name,
            "status": "ok",
            "docs": "/docs",
        }

    def _health_payload() -> Dict[str, Any]:
        db_ok = mongo_manager.ping()
        return {
            "status": "healthy" if db_ok else "degraded",
            "database": "connected" if db_ok else "unavailable",
            "scheduler_running": retention_scheduler.is_running,
            "retention_hours": settings.retention_hours,
        }

    @app.get("/health", tags=["Health"])
    def health_root() -> Dict[str, Any]:
        return _health_payload()

    @app.get(f"{prefix}/health", tags=["Health"])
    def health_api() -> Dict[str, Any]:
        return _health_payload()

    @app.get(f"{prefix}/retention/policy", tags=["Retention"])
    def retention_policy() -> Dict[str, Any]:
        return {
            "application_retention_hours": settings.retention_hours,
            "cleanup_interval_minutes": settings.cleanup_interval_minutes,
            "backup_policy": (
                "Database provider automated backups (e.g., MongoDB Atlas snapshots) "
                "follow the provider's separate backup retention schedule."
            ),
            "third_party_ai_policy": (
                "When third-party AI/LLM APIs (e.g., Groq) are used by the AI module, "
                "requests and any temporary provider-side files are subject to the "
                "third-party provider's own retention and privacy policy."
            ),
            "audit_log_policy": (
                "Deletion audit logs (document_id, timestamps, status only—no contract text) "
                "are retained separately to verify compliance with deletion jobs."
            ),
        }

    return app


app = create_app()
