# Member 3 – AI & Document Intelligence Module

This package implements document extraction, OCR fallback, Groq-powered structured contract analysis, ChromaDB + Hugging Face Sentence Transformers RAG Q&A, `difflib` contract comparison, and ReportLab PDF report generation inside the existing LandLordAI FastAPI backend.

## Integration With Member 2's Backend

No Member 2 files were deleted, renamed, or overwritten. To activate Member 3's live AI provider in `backend/.env`:

```env
AI_PROVIDER_CLASS=app.ai.services.ai_service:LandLordAIProvider
GROQ_API_KEY=<your_groq_api_key>
```

Optional Member 3 environment variables (defaults shown):

```env
GROQ_MODEL=openai/gpt-oss-120b
GROQ_TIMEOUT_SECONDS=45
EMBEDDING_MODEL=sentence-transformers/all-MiniLM-L6-v2
CHROMA_PERSIST_DIR=./chroma_db
CHROMA_COLLECTION=landlordai_contracts
CHROMA_HOST=
CHROMA_PORT=8000
CHROMA_SSL=false
TESSERACT_CMD=
```

## Coordinated Interface Notes for Member 2

`LandLordAIProvider` satisfies `app.ai_integration.service.AIProviderInterface` directly. For even stronger defense-in-depth and zero text re-parsing, Member 2 can optionally update `app/ai_integration/routes.py` to pass:

1. `user_id=current_user["user_id"]` into `provider.analyze_contract(...)` and `provider.chat_with_contract(...)` so ChromaDB applies both `document_id` and `user_id` filters on every query (Member 2 already enforces ownership via `get_owned_document_or_404` before calling the provider).
2. `app/ai/reports/generator.py:generate_analysis_report_bytes` inside `app/reports/routes.py:_build_pdf_report` to serve the upgraded ReportLab PDF template directly from `GET /api/reports/{document_id}?format=pdf`.
