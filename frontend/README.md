# ClauseWise (LandLordAI) – Frontend

React + Vite + Tailwind CSS frontend for **ClauseWise – AI-Powered Contract & Agreement Explainer**, featuring plain-language contract analysis, multilingual UI and AI responses (`English`, `Hindi`, `Telugu`), RAG-powered AI Assistant (text & voice), side-by-side contract comparison, and PDF/TXT report downloads.

---

## Tech Stack (from `package.json`)

- **React** (`^18.3.1`) & **React Router DOM** (`^6.28.1`)
- **Vite** (`^6.0.7`)
- **Tailwind CSS** (`^3.4.17`) + PostCSS + Autoprefixer
- **Axios** (`^1.7.9`)
- **i18next** (`^27.2.17`) + **react-i18next** (`^18.0.5`)
- **Lucide React** (`^0.469.0`)

---

## Prerequisites

- **Node.js 18+** and **npm**
- Running **backend** server at `http://localhost:8000` (see `../backend/README.md`) unless using mock mode

---

## Folder Structure

```text
frontend/
├── src/
│   ├── components/      # Sidebar, FileUpload, LoadingSpinner, ProtectedRoute, etc.
│   ├── context/         # AuthContext (in-memory JWT/session & language sync)
│   ├── i18n/            # i18next config & locales (en.json, hi.json, te.json)
│   ├── pages/           # Dashboard, Upload, MyDocuments, Analysis, Chatbot, Compare, Reports, Privacy, Login, Register
│   ├── services/        # Axios client & API wrappers (api.js, authService.js, documentService.js)
│   ├── App.jsx          # Router & layout shell
│   └── main.jsx         # App entry point
├── .env.example
├── package.json
├── tailwind.config.js
├── vite.config.js
└── README.md
```

---

## Local Setup

1. Install dependencies:

   ```bash
   cd frontend
   npm install
   ```

2. Create `.env` from `.env.example`:

   - **Windows PowerShell**:
     ```powershell
     Copy-Item .env.example .env
     ```
   - **Linux / macOS**:
     ```bash
     cp .env.example .env
     ```

3. Configure `frontend/.env` to connect to the live FastAPI backend:

   ```env
   VITE_API_BASE_URL=http://localhost:8000/api
   VITE_USE_MOCK_API=false
   ```

   > **Note:** `.env.example` defaults `VITE_USE_MOCK_API=true` for standalone UI preview. Set `VITE_USE_MOCK_API=false` when running with the FastAPI backend.

4. Start the development server:

   ```bash
   npm run dev
   ```

   Open `http://localhost:5173` in your browser.

---

## Production Build

```bash
npm run build
npm run preview
```

---

## Environment Variables

| Variable | Description | Default |
|---|---|---|
| `VITE_API_BASE_URL` | Base URL for the FastAPI backend | `http://localhost:8000/api` |
| `VITE_USE_MOCK_API` | `true` for in-memory mock data; `false` for live backend | `true` (set `false` for backend) |

---

## Preview Mode (When `VITE_USE_MOCK_API=true`)

- **Email:** `demo@clausewise.ai`
- **Password:** `Password123!`

---

## Security & Privacy Notes

- Access tokens are never stored in `localStorage` or `sessionStorage`; Axios uses `withCredentials: true` for `HttpOnly` cookies and keeps bearer tokens in memory only.
- Application-controlled document data is scheduled for automatic deletion after 24 hours on the backend.
- ClauseWise provides AI-assisted contract explanations for informational review only and does not constitute legal advice.
