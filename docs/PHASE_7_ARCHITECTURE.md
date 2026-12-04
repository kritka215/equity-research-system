# Phase 7 — Forensic Accounting & Financial Credibility Architecture

**Date:** 2026-12-04  
**Status:** Stage 1 Architecture & Data-Gap Assessment Complete  

---

## 1. Repository & Data-Gap Assessment

### Existing Reusable Infrastructure
- **SEC Ingestion (`src/ingestion/sec_client.py`):** Provides `fetch_company_facts(cik)` and `fetch_company_submissions(cik)` with compliant SEC EDGAR User-Agent headers. Existing cached CompanyFacts JSONs exist for `MSFT`, `JPM`, `LULU`, `DECK`, `COLM`, `UAA`, `VFC`, `ONON`.
- **Market Data (`erp_core/market_data.py`):** Provides `get_prices(ticker, ...)` with local caching under `data/raw/prices/` for historical fiscal-year-end market capitalization (`price_at_fye * shares_ending`) required by public-manufacturing Altman `X4`.
- **Frozen Isolation:** All Phases 1–6 engines (`erp_core/*.py`, `erp_core/business_models/`, `erp_core/banking/`) and existing company outputs (`data/processed/{nke,ads,msft,hindunilvr,jpm}/`) remain untouched.

### Data Gaps & XBRL Handling Identified
1. **Point-in-Time Vintage (`filed` date vs restatements):** SEC CompanyFacts JSON includes multiple `10-K` observations per `end` date when a later `10-K` restates or re-presents comparative prior years. To avoid look-ahead bias, Phase 7 ingestion selects the **earliest `10-K` filing** (`min(filed)`) for each fiscal period end (`original_reported_value`) and records any subsequent restated value separately (`restated_flag`).
2. **Missing/Optional Balance Sheet Tags:**
   - Software/asset-light firms (`MSFT`, `CRM`, `ADBE`, `GOOGL`, `META`, `V`, etc.) may omit `InventoryNet` or `CostOfGoodsAndServicesSold`. Missing inputs are preserved as `NaN` (`missing_input`), never silently coerced to `0`.
   - `RetainedEarningsAccumulatedDeficit` is required for Altman `X2` and must be ingested explicitly alongside `AssetsCurrent`, `LiabilitiesCurrent`, `StockholdersEquity`, `Liabilities`, `LongTermDebtNoncurrent`, `LongTermDebtCurrent`/`ShortTermBorrowings`, `Goodwill`, and `FiniteLivedIntangibleAssetsNet`.
3. **Banks Excluded:** Financial institutions (`JPM` etc.) are excluded from industrial Beneish/Sloan/Altman scoring; `erp_core/banking/` remains separate.

---

## 2. Phase 7 Module Architecture (`erp_core/forensics/` + `src/forensics/`)

| Module | Responsibility |
|---|---|
| `erp_core/forensics/common.py` | Data quality status constants (`valid`, `partial`, `missing_input`, `not_applicable`, `invalid_denominator`, `requires_review`) and safe arithmetic helpers |
| `erp_core/forensics/beneish.py` | 8-variable Beneish M-Score (`DSRI`, `GMI`, `AQI`, `SGI`, `DEPI`, `SGAI`, `TATA`, `LVGI`) with consecutive-year & denominator checks |
| `erp_core/forensics/sloan.py` | Sloan cash-flow accrual ratio, cash conversion, earnings-vs-CFO divergence, cumulative conversion, and persistence |
| `erp_core/forensics/piotroski.py` | Standard 9-signal Piotroski F-Score with explicit partial-score & missing-input separation |
| `erp_core/forensics/altman.py` | Formulation-aware Altman `Z` (public mfg), `Z'` (private mfg), `Z''` (non-mfg), and `not_applicable` for banks |
| `erp_core/forensics/reality_checks.py` | Configurable 9-rule diagnostic engine (`RealityCheckThresholds`) with severity & magnitude tracking |
| `erp_core/forensics/universe.py` | Panel orchestration across 30–50 US non-financial companies |
| `erp_core/forensics/report.py` | Company-level and universe-level Markdown & CSV report generators |
| `src/forensics/build_us_universe.py` | SEC EDGAR + historical market cap ingestion with earliest-10-K vintage & full provenance |
| `src/forensics/build_forensic_analysis.py` | Full-universe pipeline outputting to `data/processed/forensics/` |
| `src/forensics/build_company_forensics.py` | Single-company CLI runner (supports updating/re-running one company without rebuilding universe) |
| `config/forensic_universe.yaml` | Configurable 30–50 company universe, sector/Altman classification, and reality-check thresholds |
