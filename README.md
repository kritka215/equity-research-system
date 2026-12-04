# Equity Research & Valuation Platform

An institutional, company-agnostic Equity Research & Valuation Workstation combining a frozen Phases 1–10 analytical backend (`master`) with a Phase 11 Next.js workstation and multi-page PDF report generator (`frontend`).

## Branch Architecture
- **`master` (`ff4fdfc`):** Frozen Phases 1–10 analytical backend (Financials, Forecasting, Market Intelligence, DCF/Residual Income Valuation, Forensics, SEC Filings & NLP, Quantitative Backtesting, Integrated Thesis & Reporting).
- **`frontend`:** Phase 11 API adapter (`src/api/server.py`, `src/api/report_pdf.py`) and 11-module Next.js 15 workstation (`frontend/`).

## Key Capabilities
- **11-Module Research Workflow:** Research Overview, Company Profile, Industry & Competitive Landscape, Financial Analysis & 3-Statement Accounting (Reported, Common-Size, YoY, CSV Export, Automated Reconciliation Checks, DuPont 3/5-Step, Automatic Insight Engine), Forecasting, Valuation (DCF/RI Bridge, Comps, Sensitivity, Reconciled Assumption Register), Risk & Forensic Analysis, Filings & NLP Intelligence, Macro & Market Intelligence, Investment Thesis, and Equity Research Report.
- **Multi-Page Institutional PDF Generator:** Generates an 8-page+ sell-side-style PDF report on demand via `/api/company/{ticker}/pdf`.
- **Validated Multi-Archetype Coverage:** `NKE` (Consumer Retail, USD), `MSFT` (Technology, USD), `HINDUNILVR.NS` (Consumer Staples, INR), `JPM` (Banking, USD), and `ADS.DE` (European Apparel, EUR).

## Local Setup

### 1. Python Backend & API Server
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env

# Start the Phase 11 API server (serves JSON bundles + PDF reports)
.\.venv\Scripts\python.exe -m src.api.server --host 127.0.0.1 --port 8000
```

### 2. Next.js Frontend Workstation
```powershell
cd frontend
Copy-Item .env.example .env.local
npm install
npm run build
npm run start
```
Open `http://localhost:3000`.

## Running Tests
```powershell
# Backend & API adapter suite
.\.venv\Scripts\python.exe -m pytest tests/ -q

# Frontend unit tests, typecheck & production build
cd frontend
npm test
npx tsc --noEmit
npm run build
```

## Documentation
See `docs/` for full architecture, audit, specification, validation, and deployment-readiness documentation (`docs/DEPLOYMENT_READINESS.md`).
