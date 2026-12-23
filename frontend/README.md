# ClauseWise – AI Contract Explainer (Frontend)

Modern, responsive React + Vite + Tailwind CSS frontend for explaining complex contracts and legal agreements with plain-language summaries, clause identification, important dates, neutral review flags, contract comparisons, and source-grounded Q&A.

## Tech Stack

- React.js (JavaScript)
- Vite
- Tailwind CSS
- Axios
- React Router DOM
- Lucide React Icons

## Setup

```bash
cd frontend
npm install
cp .env.example .env
npm run dev
```

For production builds:

```bash
npm run build
npm run preview
```

## Environment Variables

See `.env.example`:

- `VITE_API_BASE_URL` — Base URL for the backend API (default: `http://localhost:8000/api`, matching `docs/API_CONTRACT.md`).
- `VITE_USE_MOCK_API` — Set to `true` to use temporary in-memory mock data while backend endpoints are unavailable. Set to `false` to send all requests directly to the live API.

## Preview Mode Credentials

When `VITE_USE_MOCK_API=true`, you can sign in with:

- **Email:** `demo@clausewise.ai`
- **Password:** `Password123!`

You can also register a new temporary account in memory on the `/register` page.

## Backend API Endpoints

Centralized in `src/services/api.js`, `src/services/authService.js`, and `src/services/documentService.js`:

- `POST /auth/register`
- `POST /auth/login`
- `GET /documents`
- `POST /documents/upload`
- `GET /documents/{id}`
- `DELETE /documents/{id}`
- `GET /analysis/{id}`
- `POST /analysis/{id}/run`
- `POST /chat/{id}`
- `POST /compare`
- `GET /reports/{id}`

## Security Notes

- Access tokens are **never** stored in `localStorage` or `sessionStorage`.
- Axios is configured with `withCredentials: true` so `HttpOnly; Secure` cookies work automatically when provided by the backend. Bearer tokens returned in JSON are kept solely in memory.
- Protected dashboard pages require authentication via `ProtectedRoute`.
- Application-controlled document data is described as scheduled for deletion after 24 hours; backups and third-party AI provider retention remain governed by their respective policies.

## Disclaimer

ClauseWise provides AI-assisted document explanations for informational purposes only. It does not determine legal validity or provide professional legal advice.
