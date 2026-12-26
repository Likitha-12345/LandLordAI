# AI Contract & Agreement Explainer – Backend (Member 2)

FastAPI backend providing authentication, MongoDB Atlas persistence, AES-256-GCM encrypted GridFS file storage, document management APIs, Member 3 AI/RAG integration interfaces, in-memory report generation, and automatic 24-hour deletion with retry and audit logging.

---

## Tech Stack

- **Python 3.11+** / **FastAPI** / **Uvicorn**
- **MongoDB Atlas** (`pymongo[srv]`) + **GridFS** (`contract_files` bucket)
- **Argon2id** password hashing (`argon2-cffi`)
- **JWT** access tokens with unique `jti` + MongoDB revocation list (`PyJWT`)
- **AES-256-GCM** encryption at rest with `document_id` AAD binding (`cryptography`)
- **APScheduler** hourly retention cleanup with MongoDB distributed lease lock
- **SlowAPI** rate limiting + strict CORS + security response headers
- **ReportLab** in-memory PDF report generation (no permanent disk writes)
- **PyTest** + `mongomock` automated test suite

---

## Folder Structure

```text
backend/
├── app/
│   ├── main.py                  # FastAPI app, CORS, security headers, health checks
│   ├── config.py                # Pydantic settings & key validation
│   ├── database/
│   │   ├── mongodb.py           # MongoDB Atlas connection manager
│   │   └── collections.py       # Collection names & index creation
│   ├── auth/
│   │   ├── routes.py            # /api/auth/register, /login, /logout, /me
│   │   ├── service.py           # Argon2id hashing, JWT creation/revocation
│   │   └── dependencies.py      # Bearer/cookie JWT verification
│   ├── documents/
│   │   ├── routes.py            # Upload, list, get, download, delete APIs
│   │   ├── upload.py            # Validate -> encrypt -> GridFS -> metadata
│   │   ├── storage.py           # GridFSBucket wrapper
│   │   └── encryption.py        # AES-256-GCM helpers for binaries & text
│   ├── security/
│   │   ├── permissions.py       # Strict user-level ownership checks
│   │   ├── validation.py        # Size, MIME, extension & magic-byte checks
│   │   └── limiter.py           # Shared SlowAPI limiter
│   ├── retention/
│   │   └── cleanup.py           # 24-hour deletion pipeline, retries & APScheduler
│   ├── ai_integration/
│   │   ├── service.py           # AIProviderInterface adapter for Member 3
│   │   └── routes.py            # /analysis, /chat, /compare APIs
│   ├── reports/
│   │   └── routes.py            # /api/reports/{id}?format=pdf|txt|json
│   ├── models/
│   │   └── document_models.py   # MongoDB record builders & serializers
│   ├── schemas/                 # Pydantic request/response models
│   └── tests/                   # PyTest unit & integration tests
├── requirements.txt
├── .env.example
└── README.md
```

---

## Local Setup

1. Create and activate a virtual environment:

   ```bash
   cd backend
   python -m venv .venv
   # Windows PowerShell:
   .\.venv\Scripts\Activate.ps1
   # Linux/macOS:
   source .venv/bin/activate
   ```

2. Install dependencies:

   ```bash
   pip install -r requirements.txt
   ```

3. Copy `.env.example` to `.env` (never commit `.env`):

   ```bash
   cp .env.example .env
   ```

4. Generate strong secrets and paste them into `.env`:

   ```bash
   # JWT_SECRET
   python -c "import secrets; print(secrets.token_urlsafe(48))"

   # ENCRYPTION_KEY (32 bytes base64 for AES-256-GCM)
   python -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())"
   ```

5. Run the API server locally:

   ```bash
   uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
   ```

   Open interactive docs at `http://localhost:8000/docs`.

---

## Connecting Member 1 (React + Vite Frontend)

In `frontend/.env`, set:

```env
VITE_API_BASE_URL=http://localhost:8000/api
VITE_USE_MOCK_API=false
```

And in `backend/.env`, set:

```env
FRONTEND_URL=http://localhost:5173
```

Multiple origins are supported as a comma-separated list (e.g., `http://localhost:5173,https://your-frontend.onrender.com`).

---

## Connecting Member 3 (AI, NLP, RAG & ChromaDB)

Member 3's module implements `AIProviderInterface` from `app/ai_integration/service.py`:

- `extract_text(document_id, file_bytes, mime_type, filename, ocr_enabled)`
- `analyze_contract(document_id, text, filename, language)`
- `chat_with_contract(document_id, question, language, analysis, history)`
- `compare_contracts(file1_bytes, file1_name, file1_mime, file2_bytes, file2_name, file2_mime)`
- `delete_vector_embeddings(document_id)` -> deletes ChromaDB chunks & embeddings
- `delete_third_party_files(document_id, external_file_refs)` -> deletes external provider files

Wire it up via environment variable:

```env
AI_PROVIDER_CLASS=path.to.member3_module:Member3AIProvider
```

Or programmatically during startup via `set_ai_provider(instance)`.

### Persistent ChromaDB Coordination

Do **not** store ChromaDB files on Render's ephemeral local filesystem. Coordinate with Member 3 to use either:
- Chroma Cloud / managed vector database, or
- A dedicated Render service with a mounted Persistent Disk running Chroma server (`HttpClient`).

---

## Running Tests

```bash
cd backend
pytest -v
```

Tests run against `mongomock` and an in-memory GridFS double — they never touch production contracts or MongoDB Atlas.

---

## Render Deployment

1. Create a **Web Service** on Render pointing to the `backend` root directory.
2. **Build Command**: `pip install -r requirements.txt`
3. **Start Command**:
   ```bash
   uvicorn app.main:app --host 0.0.0.0 --port $PORT
   ```
4. **Health Check Path**: `/api/health`
5. Set environment variables in the Render dashboard (`APP_ENV=production`, `MONGODB_URI`, `DATABASE_NAME`, `JWT_SECRET`, `ENCRYPTION_KEY`, `FRONTEND_URL`, `GROQ_API_KEY`, `COOKIE_SECURE=true`, `ENABLE_SCHEDULER=true`).
6. **Prevent duplicate cleanup jobs**: Run Uvicorn with a single worker (`--workers 1`, the default) OR run the scheduler in one dedicated background worker (`ENABLE_SCHEDULER=false` on web replicas). In addition, `cleanup.py` acquires an atomic MongoDB lease lock in `scheduler_locks`.
7. **No permanent disk writes**: Original contracts are AES-256-GCM encrypted in MongoDB GridFS, extracted text is encrypted in MongoDB, and PDF/TXT reports are streamed from memory.

---

## Retention, Backups & Third-Party Disclosure

- **Application-controlled retention**: Documents expire **24 hours** after upload (`RETENTION_HOURS=24`). APScheduler runs every hour to delete:
  1. Original encrypted binary from GridFS
  2. Encrypted extracted text from `extracted_text`
  3. Analysis from `contract_analysis`
  4. Chat history from `chat_history`
  5. ChromaDB vectors/chunks via Member 3's hook
  6. Third-party AI file refs via Member 3's hook
  7. Document metadata from `documents` (retained minimally as `deletion_pending` only while retries are active)
- **Audit logs**: `deletion_logs` stores `document_id`, timestamps, step outcomes, and retry counts — **never** contract text — and is excluded from cleanup.
- **Database backups**: Managed database providers (e.g., MongoDB Atlas snapshots) follow their own separate backup retention schedule outside the application's 24-hour purge.
- **Third-party AI providers**: Any contract text or files sent to external LLM APIs (e.g., Groq) are governed by that provider's separate retention and privacy policy.
