# Phase 11 — Frontend Analytical Quality Audit

**Branch:** `frontend`  
**Scope:** End-to-end audit of API adapter (`src/api/server.py`) and frontend analytical views (`frontend/src/`) across five validation companies representing distinct business models and reporting currencies: `NKE` (USD, Apparel/Consumer), `MSFT` (USD, Technology), `HINDUNILVR.NS` (INR, Consumer Staples), `JPM` (USD, Banking), and `ADS.DE` (EUR, European Apparel).

---

## 1. Root-Cause Classification Framework

To avoid conflating backend modeling issues with frontend presentation bugs, every finding was classified into one of four categories:

1. **API Integration Defect (`src/api/server.py`):** Data exists in frozen Phase 1–10 `data/processed/` outputs, but `load_company_bundle()` failed to locate or normalize it.
2. **Frontend Formatting / Mapping Defect (`frontend/src/`):** Data was returned by `/api/companies/{ticker}` correctly, but rendered with raw decimals, incorrect units, missing columns, or raw JSON dumps.
3. **Analytical Synthesis Gap (`frontend/src/`):** Raw tables were displayed without unit clarity, historical-vs-forecast separation, visual valuation bridges, or data-driven analytical commentary.
4. **Genuine Structural / Archetype Limitation:** Expected absence of an industrial schedule for a specific archetype (e.g., `JPM` banking uses Residual Income instead of industrial FCFF; Phase 5/6 companies do not emit separate `forecast_base_fcff.csv`).

---

## 2. Module-by-Module Audit Findings

### 2.1 Forecasts Integration (API Integration Defect — Critical)
- **Observed Symptom:** Forecasts tab rendered empty for `NKE`, `MSFT`, `HINDUNILVR.NS`, and `ADS.DE`.
- **Root Cause 1 (NKE):** `data/processed/nke/` contains both a `forecasting/` subdirectory and flat `forecast_base_income.csv` / `forecast_bull_income.csv` / `forecast_bear_income.csv` / `forecast_base_fcff.csv` files directly in `data/processed/nke/`. `server.py` previously selected `proc_dir / "forecasting"` exclusively whenever that folder existed, skipping the flat files.
- **Root Cause 2 (MSFT, HINDUNILVR.NS, ADS.DE):** `data/processed/{msft,hindunilvr,ads}/forecasting/` store `forecast_income_statement.csv` (with a `scenario` column containing `base`, `bull`, `bear` rows) rather than separate `forecast_base_income.csv` files.
- **Root Cause 3 (JPM):** Banking archetype uses Residual Income schedules under `valuation/residual_income_schedule.csv` rather than industrial income/FCFF forecasts (genuine archetype difference).

### 2.2 Valuation Details Integration (API Integration Defect — High)
- **Observed Symptom:** `NKE` missed `dcf_valuation_summary.csv`, `dcf_scenario_valuation.csv`, `dcf_sensitivity_per_share.csv`, `comps_implied_value_per_share.csv`, and `comps_peer_multiples.csv` in `valuation_details`.
- **Root Cause:** Same directory-selection issue (`proc_dir / "valuation"` existed, causing `server.py` to skip flat valuation CSVs in `data/processed/nke/`).

### 2.3 Financial Statements & Ratios (Frontend Formatting & Interpretation Defect — High)
- **Observed Symptom:** `performance_ratios` rendered raw 3-decimal floats (`0.446`, `2.410`, `103.140`) without `%`, `x`, or `days` units, and lacked sub-tabs separating Income, Balance Sheet, Cash Flow, Profitability, Liquidity/Leverage, Efficiency/Working Capital, DuPont, and Cash Flow Quality.
- **Root Cause:** `FinancialsView` used a generic `formatNum(r[k], 3)` fallback instead of a unit-aware metric registry.

### 2.4 Valuation & Assumption Register (Frontend Presentation & Synthesis Defect — High)
- **Observed Symptom:** Missing visual DCF/Residual Income bridge, no filtering on the Assumption Register (`FACT` / `MODEL ESTIMATE` / `ANALYST JUDGMENT` / valuation-incorporated), and mixed formatting on sensitivity/comps tables.

### 2.5 Research Report Reader (Frontend Presentation Defect — Critical)
- **Observed Symptom:** `ResearchReportView` dumped raw `<pre>{JSON.stringify(content, null, 2)}</pre>` blocks across all 15 sections instead of formatted report cards, tables, and epistemic tags.

### 2.6 Macro Transmission (Analytical Clarity Gap — Medium)
- **Observed Symptom:** Observed FRED series (`FACT`) and company operating exposures (`ANALYST JUDGMENT`) appeared in one flat table without contextual explanation of local vs. US benchmark proxies for non-USD companies (`HINDUNILVR.NS`, `ADS.DE`).
