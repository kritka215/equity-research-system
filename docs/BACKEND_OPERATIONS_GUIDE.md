# Backend Operations Guide (Phases 1–10)

## 1. Environment Setup
- **Python Environment:** `c:\Users\GUDIA\Downloads\equity-research-system\.venv\Scripts\python.exe` (Python 3.14.0).
- **Install dependencies (if recreating `.venv`):** `pip install -r requirements.txt`

## 2. Standard Execution Commands

### Integrated Research Report (Phase 10 — Single Ticker Entry Point)
```powershell
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker NKE
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker MSFT
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker HINDUNILVR.NS
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker JPM
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker ADS.DE
```
Outputs are written to `data/processed/integrated_research/<SLUG>/` and archived under `history/run_<UTC>/`.

### Upstream Phase Pipelines (Phases 5–9)
- **Phase 5 (`ADS.DE`):** `.\.venv\Scripts\python.exe -m src.pipeline.run_ads_pipeline`
- **Phase 6 (`MSFT`, `HINDUNILVR.NS`, `JPM`):**
  - `.\.venv\Scripts\python.exe -m src.pipeline.run_msft_pipeline`
  - `.\.venv\Scripts\python.exe -m src.pipeline.run_hul_pipeline`
  - `.\.venv\Scripts\python.exe -m src.pipeline.run_jpm_pipeline`
- **Phase 7 (37-Company Forensics):** `.\.venv\Scripts\python.exe -m src.forensics.build_forensics_universe`
- **Phase 8 (SEC Filing NLP):** `.\.venv\Scripts\python.exe -m src.text_intelligence.build_text_intelligence` (add `--ingest` to refresh SEC EDGAR downloads)
- **Phase 9 (Market Efficiency & Backtesting):** `.\.venv\Scripts\python.exe -m src.backtesting.build_backtesting_suite`

### Full Test Suite
```powershell
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

## 3. Troubleshooting
- **Unknown Ticker Error:** Ensure the ticker is defined in `config/integrated_research.yaml` (`company_aliases`), `config/<SLUG>.yaml`, or `config/forensic_universe.yaml`.
- **FinBERT Unavailable:** Expected in Python 3.14 `.venv` without `torch`/`transformers`; `finbert_status` is recorded as `unavailable_dependency` and probabilities remain `NaN`.
- **SEC EDGAR Rate Limits:** `config/text_intelligence.yaml` sets `rate_limit_seconds: 0.2` with a compliant `User-Agent`; raw HTML filings are cached under `data/raw/sec/filings/` to avoid redundant downloads.
