"""FastAPI router exports for Member 3 universal chat, voice, and multilingual analysis endpoints."""

from app.ai.routes.analysis_routes import router as multilingual_analysis_router
from app.ai.routes.chat_routes import router as chat_router
from app.ai.routes.voice_routes import router as voice_router
from app.ai.routes.voice_routes import speech_router

__all__ = ["chat_router", "multilingual_analysis_router", "speech_router", "voice_router"]
