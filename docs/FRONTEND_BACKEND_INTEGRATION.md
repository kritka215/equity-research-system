# Frontend–Backend Integration Specification

## 1. Local Python API Adapter (`src/api/server.py`)
Implemented using Python's built-in `http.server.ThreadingHTTPServer` so zero extra Python dependencies were added to `.venv` and frozen Phases 1–10 modules remain untouched.

## 2. Endpoints
- `GET /api/health` -> `{status: "ok", backend_frozen: true}`
- `GET /api/companies` -> Lists all 5 primary cases (`NKE`, `MSFT`, `HINDUNILVR.NS`, `JPM`, `ADS.DE`) plus the 37-company `forensic_universe.yaml` directory (40 deduplicated entries total).
- `GET /api/company/{ticker}/bundle` -> Loads real Phases 1–10 JSON/CSV outputs (`phase10`, `financials`, `forecasts`, `valuation_details`, `industry`, `forensics`, `nlp`, `quant`). Returns HTTP `404` for unknown tickers.
- `POST /api/company/{ticker}/run` -> Launches `build_integrated_research(ticker)` asynchronously via `ThreadPoolExecutor` and returns `{job_id, status: "running"}` (HTTP `202`).
- `GET /api/jobs/{job_id}` -> Returns job status (`running`, `completed`, `failed`).
- `POST /api/company/{ticker}/macro-shock` -> Executes `propagate_macro_shock_to_valuation()` for interactive yield-curve shock testing (`-100`, `-50`, `+50`, `+100`, `+200 bps`).
- `GET /api/company/{ticker}/pdf` -> Streams `data/processed/integrated_research/<SLUG>/research_report.pdf`.

## 3. Next.js Proxy
`frontend/next.config.ts` rewrites `/api/:path*` to `${NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000"}/api/:path*`, avoiding CORS complexity in local development and production builds.
