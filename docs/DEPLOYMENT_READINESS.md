# Deployment Readiness & Hosting Architecture (`DEPLOYMENT_READINESS.md`)

**Date:** 2026-12-04  
**Branch:** `frontend`

---

## 1. Why Static Export Is Not Supported
The Next.js frontend (`frontend/next.config.ts`) relies on:
1. Dynamic App Router routes (`/company/[ticker]`).
2. Server-side API rewrites (`/api/:path*` -> `${NEXT_PUBLIC_API_BASE}/api/:path*`).
3. Live Python backend endpoints (`/api/companies`, `/api/company/{ticker}/bundle`, `/api/company/{ticker}/pdf`, `/api/company/{ticker}/run`, `/api/company/{ticker}/macro-shock`).

Therefore, the application must be deployed as a **two-service architecture**: a Node.js Next.js frontend and a Python HTTP backend with access to `data/processed/`.

---

## 2. Recommended Hosting Architecture

| Component | Recommended Host | Runtime / Start Command | Notes |
|---|---|---|---|
| **Frontend (`frontend/`)** | **Vercel** (or Render Web Service) | `npm run build` / `npm run start` | Set Root Directory to `frontend` and configure `NEXT_PUBLIC_API_BASE` to the Python backend URL. |
| **Python Backend (`src/api/`)** | **Render / Railway / Fly.io** (with Persistent Disk) | `python -m src.api.server --host 0.0.0.0 --port $PORT` | Requires Python 3.11+ (`requirements.txt`) and `data/processed/` (`48.82 MB`) mounted on disk. |

---

## 3. Environment Variables

### Frontend (`frontend/.env.local` / Vercel Env)
- `NEXT_PUBLIC_API_BASE`: Full HTTPS URL of the deployed Python backend (e.g., `https://equity-research-api.onrender.com`), with no trailing slash.

### Backend (Render / Railway Env)
- `HOST`: `0.0.0.0`
- `PORT`: Provided automatically by the host (`src/api/server.py` reads `PORT` env var by default).
- `FRED_API_KEY` *(optional)*: Required only if re-fetching live FRED macro series.
- `SEC_USER_AGENT` *(optional)*: Required only if re-fetching SEC EDGAR filings.

---

## 4. Data Dependencies & Large-File Audit
Because `.gitignore` excludes `data/raw/*`, `data/processed/*`, and `data/external/*` to keep the Git repository lightweight:
- **`data/raw/` (`364` files, `500.01 MB`):** Not required at runtime for serving precomputed company bundles; only needed if re-running raw ingestion from scratch.
- **`data/processed/` (`649` files, `48.82 MB`, max file `filing_corpus.parquet` at `5.91 MB`):** **Required at runtime** by `src/api/server.py` to serve company financials, forecasts, valuations, forensics, NLP, quant, and PDF reports.
  - **Provisioning Strategy:** Upload/sync `data/processed/` (`48.82 MB`) to the backend host's persistent disk (e.g., `/opt/render/project/src/data/processed` or S3/R2 sync on startup).
- **`data/external/` (`52` files, `8.88 MB`):** Only needed if re-running Phase 8 Loughran-McDonald dictionary scoring.
