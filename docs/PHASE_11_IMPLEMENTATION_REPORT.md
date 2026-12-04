# Phase 11 — Product Reset Implementation Report (`PHASE_11_IMPLEMENTATION_REPORT.md`)

**Date:** 2026-12-04  
**Branch:** `frontend` (Frozen Phases 1–10 `master` baseline untouched)

---

## 1. What Was Wrong With the Previous Product
1. **Dark Terminal Layout & Disconnected Modules:** Presented raw backend CSVs/JSONs without an analyst workflow, executive synthesis, or progressive disclosure.
2. **Broken Financial Statement Presentation:** Substituted a single flat table for conventional multi-year Income Statement, Balance Sheet, and Cash Flow Statements; lacked Common-Size (`%`), YoY (`%` / `bps`), and 3-statement reconciliation checks.
3. **DuPont & Unit Corruption (Issue 1 & 6):** DuPont fields (`roe_3step`, `roe_5step`, `tax_burden`, `interest_burden`, `recon_error_3step`) and forecast/valuation ratios (`growth`, `terminal_g`, `tv_share`, `reinvestment_rate`) fell back to `$M` currency formatting.
4. **Incomplete API Forecast Normalization (Issue 2):** `src/api/server.py` skipped flat `nke/forecast_*.csv` files when `forecasting/` existed, and failed to split bundled `Base`/`Bull`/`Bear` rows in `forecast_balance_sheet.csv` (18 rows) and `forecast_cash_flow.csv` (15 rows) for `MSFT`, `HINDUNILVR.NS`, and `ADS.DE`.
5. **Misleading Assumption Register Reconciliation (Issue 3):** Frozen Phase 10 `assumption_register` JSON omitted `valuation_incorporated`, causing the UI to display `NO` for core DCF inputs (`wacc`, `revenue_growth`, `base_revenue`).
6. **Under-surfaced Provisional Valuation Caveats (Issue 4):** `ADS.DE` (`PROVISIONAL_UNADJUSTED_IFRS16`) and `HINDUNILVR.NS` caveats were not surfaced consistently across Overview, Valuation, Thesis, and Report.
7. **Generic Commentary & Raw Report Dump (Issue 5):** Two-line commentary restated numbers without hypotheses or next steps, and `ResearchReportView` dumped raw `JSON.stringify`.

---

## 2. What Has Been Rebuilt
- **Institutional Light Research Workstation (`globals.css`, `Badges.tsx`, `CompanyHeader.tsx`, `SidebarNav.tsx`):** Clean high-contrast `#f8fafc` / `#ffffff` research UI with 12 workflow-ordered modules (`Research Overview`, `Financial Statements`, `Financial Analysis`, `Industry & Peers`, `Forecast Model`, `Macro Intelligence`, `Filings & NLP`, `Forensic Analysis`, `Quantitative Signals`, `Valuation`, `Investment Thesis`, `Research Report`) and optional dark-mode toggle.
- **API Adapter Remediations (`src/api/server.py`):**
  - Multi-directory lookup (`[proc_dir, proc_dir / "forecasting"]` and `[proc_dir, proc_dir / "valuation"]`).
  - Automatic `Base`/`Bull`/`Bear` scenario splitting across Income, Balance Sheet, and Cash Flow forecast CSVs.
  - Programmatic `_reconcile_assumption_register()` deriving `valuation_incorporated` and `affected_model_fields`.
- **Conventional 3-Statement Engine (`frontend/src/lib/statements.ts`):** Columnar Income Statement, Balance Sheet, Cash Flow Statement (plus Banking Income & Capital statements for `JPM`), Common-Size (`% Rev` / `% Assets`), YoY (`%` / `bps`), and `runStatementReconciliations()`.
- **Automatic Financial Insight Engine (`frontend/src/lib/insightEngine.ts`, `FinancialAnalysisView.tsx`):** Materiality-ranked insights covering Growth vs. EBIT operating leverage, SG&A expense intensity, Inventory vs. Revenue divergence, Cash Conversion (`CFO/NI`), Net Debt/EBITDA, Cash Conversion Cycle, Banking NIM/Credit, and 3-Step & 5-Step DuPont ROE with explicit hypotheses and analyst next steps.
- **Valuation, Thesis & Research Report (`ValuationIndustryMacroViews.tsx`, `ThesisAndReportViews.tsx`):** Visual DCF/Residual Income bridge, `PROVISIONAL_UNADJUSTED_IFRS16` caveat banners across Overview/Valuation/Thesis, reconciled Assumption Register (`In Valuation: YES/NO` + `Affected Fields`), and recursive formatted Research Report reader with print/PDF export.
