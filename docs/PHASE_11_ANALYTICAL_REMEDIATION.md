# Phase 11 — Data & Analytical Integrity Remediation (`PHASE_11_ANALYTICAL_REMEDIATION.md`)

**Date:** 2026-12-04  
**Branch:** `frontend`

---

## 1. Remediation Actions Executed

### R1. Scenario-Split Forecast Normalization (`src/api/server.py`)
- **Defect:** `forecast_balance_sheet.csv` and `forecast_cash_flow.csv` in `data/processed/{msft,hindunilvr,ads}/forecasting/` bundle `Base`, `Bull`, and `Bear` scenarios in one CSV (18 and 15 rows respectively). Only `forecast_income_statement.csv` was being split by `scenario`.
- **Fix:** Generalized scenario splitting in `load_company_bundle()` across income, balance sheet, and cash flow forecast CSVs into `forecast_{base,bull,bear}_{income,balance,cashflow}`.

### R2. Programmatic Assumption Register Reconciliation (`src/api/server.py`)
- **Defect:** Phase 10 `assumption_register` records lacked a `valuation_incorporated` flag, causing the UI to render `NO` for core DCF inputs (`wacc`, `revenue_growth`, `base_revenue`).
- **Fix:** Added `_reconcile_assumption_register()` in `src/api/server.py` (non-destructive enrichment on API response without modifying frozen Phase 10 JSON files) that deterministically computes:
  - `valuation_incorporated` (`bool`): `True` when `model_variable` is a direct model/valuation input (`base_revenue`, `revenue_growth`, `wacc`, `discount_rate`, `terminal_growth`, `cost_of_equity`, `ebit_margin`, `roe`) or `valuation_impact` explicitly links to `DCF` / `Residual Income` / `FCFF` / `Forecast` (and not a passive macro proxy with `assumption_category == "Macro Driver"` unless directly mapped to `wacc`/`cost_of_equity`).
  - `affected_model_fields` (`list[str]`): Exact downstream variables affected (e.g., `["dcf.wacc", "dcf.terminal_value", "dcf.equity_value_per_share"]`).
  - `reconciliation_note`: Explains how the assumption enters the forecast/valuation pipeline.

### R3. Provisional Valuation & Data Quality Gate Surfacing (`src/api/server.py` + Frontend)
- **Fix:** Surfaced `data_quality_gate` and `dcf_summary[].status` (`PROVISIONAL_UNADJUSTED_IFRS16`, `PROVISIONAL_DIAGNOSTIC_METHOD_A`) in a dedicated `valuation_caveats` summary on `Overview`, `Valuation`, `Thesis`, and `Research Report` so provisional valuations (such as `ADS.DE` and `HINDUNILVR.NS`) cannot be mistaken for definitive investment conclusions.

### R4. DuPont & Metric Unit Registry (`frontend/src/lib/format.ts`)
- **Fix:** Added explicit unit mappings for all DuPont 3-step and 5-step fields (`roe_3step`, `roe_5step`, `roe_direct`, `ebit_margin`, `net_margin` -> `%`; `asset_turnover`, `equity_multiplier`, `tax_burden`, `interest_burden` -> `x`; `recon_error_3step` -> scientific/numeric check), plus all working capital, liquidity, leverage, cash-flow quality, and banking metrics.

### R5. Frozen Backend Policy
- **Zero changes** were made to `erp_core/`, `src/phase*`, or `master` branch outputs. All data enrichments occur purely in the Phase 11 API adapter (`src/api/server.py`) and frontend analytics engine (`frontend/src/lib/`).
