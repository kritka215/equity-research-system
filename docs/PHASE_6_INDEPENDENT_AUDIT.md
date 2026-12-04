# Phase 6 — Independent Financial Methodology & Architecture Audit

**Audit Date:** 2026-12-04  
**Mode:** Audit-Only (zero code, configuration, or output modifications performed during audit)  
**Test Suite Baseline Observed:** `56/56` passing (`pytest tests/ -v`)

---

## Executive Summary of Findings

| Finding ID | Category | Severity | Affected Module / Company | Summary |
|---|---|---|---|---|
| **F6-01** | Verified & Correct | Informational | `MSFT` (`msft_normalization.py`, `run_msft_pipeline.py`) | FY2020–FY2026 US GAAP SEC CompanyFacts (`CIK0000789019`) ingestion, `GP - SGA = EBIT` (`diff = 0.0`), `A - L - E = 0.0`, CapEx `$115,948M`, SBC `$12,405M`, RPO `$684,000M`, Contract Liabilities `$75,712M`, WACC `9.14%`, Gordon `$371.02/sh`, ex-SBC `$333.44/sh`, Reverse-DCF `4.62%` all verified exact. |
| **F6-02** | Recommended Improvement | **Medium** | `MSFT` Segment Disclosures (`run_msft_pipeline.py:201-208`) | SEC CompanyFacts JSON lacks dimensional segment axes, **but** Microsoft's official FY2026 10-K (`0001193125-26-323660`, `R107.htm` & `R85.htm`) **does** disclose exact PBP (`$139,996M`), Intelligent Cloud (`$137,791M`), and MPC (`$54,052M`) revenue (`sum = $331,839M`), operating income, and unearned revenue. A filing-note (`R*.htm` / iXBRL) ingestion adapter is needed. |
| **F6-03** | Incorrect / Inconsistent | **Medium** | `MSFT` R&D Cap Bridge (`technology.py:150-156`) | `compute_rd_capitalization_adjustment` computes `reported_roic = 30.83%` (FY2026) using **year-end** invested capital (`$405,838M`), whereas `erp_core/performance.py` (`performance_ratios.csv`) reports `35.86%` using **average** invested capital. Both are internally valid, but the denominator basis differs. |
| **F6-04** | Verified & Correct | Informational | `HINDUNILVR.NS` (`hul_normalization.py`, `fmcg_economics.py`) | Statements are **Consolidated** Ind AS (`Minority Interest ₹2,690M`, `Goodwill ₹180,620M`), properly scaled from INR to **INR Millions**, with `March 31` FYE (`FY2023–FY2026`). Hand-calculated FY2026 `DSO = 19.34d`, `DIO = 53.23d`, `DPO = 148.12d`, **`CCC = -75.54d`**, `GM = 48.50%`, `EBIT% = 21.52%`, `A&P% = 13.27%`, `FCF Margin = 15.12%` match outputs identically. |
| **F6-05** | Incorrect / Inconsistent | **High** | `HINDUNILVR.NS` Net Income (`hul_normalization.py:40`) | `LINE_MAP["net_income"]` prioritizes `"Net Income"` (`₹150,400M`) ahead of `"Net Income Continuous Operations"` (`₹106,520M`). FY2026 `Net Income` includes **`₹44,070M` of `Net Income Discontinuous Operations`** (ice cream demerger gain), distorting FY2026 `ROE` (`30.65%` vs `~21.8%` continuing), `CFO/NI` (`0.73x` vs `1.03x`), and dividend payout (`67.3%` vs `95.0%`). Forecast `EBIT`/`NOPAT`/`FCFF` is unaffected. |
| **F6-06** | Unverified / Third-Party Source | **Medium** | `HINDUNILVR.NS` Raw Source (`hul_normalization.py:70-75`) | Historical HUL statements rely solely on `yfinance` (`HINDUNILVR_NS_*.csv`) without an `ifrs_official_verification.csv`-style cross-check against HUL's BSE/NSE Annual Report PDF. |
| **F6-07** | Correct but Provisional | **Medium** | `HINDUNILVR.NS` WACC & DCF (`HINDUNILVR.yaml:28-38`, `dcf_summary.csv`) | WACC (`12.32%`: India 10Y G-Sec `7.38%`, Blume beta `0.763`, provisional India ERP `6.50%`), `Net Debt = -₹69,310M` (incl. `₹14,780M` Ind AS 116 leases), and Gordon DCF **`₹946.80/sh`** (`Value Driver ₹829.59/sh`) reconstruct identically. Market price `₹2,052.50/sh` implies `g ≈ 9.35%` in perpetuity at `12.32%` WACC (or multi-decade high-RONIC compounding). `6.50%` India ERP and forward VPM assumptions lack an automated Damodaran table fetch and remain provisional. |
| **F6-08** | Verified & Correct | Informational | `HINDUNILVR.NS` Ind AS 116 Consistency (`HINDUNILVR.yaml:47-48`) | Unlike Adidas (`da_pct 4.5%` vs `capex_pct 2.2%`), HUL's `da_pct` (`2.3%→2.2%`) and `capex_pct` (`2.2%→2.1%`) are closely matched (`0.1%` gap), and `₹14,780M` lease liabilities are consistently included in Net Debt. |
| **F6-09** | Verified & Correct | Informational | Peer Benchmarking (`run_msft_pipeline.py`, `run_hul_pipeline.py`) | Both peer benchmarking pipelines executed cleanly: Tech (`GOOGL`, `AMZN`, `ORCL`, `CRM`, `ADBE`) separates `direct_cloud_software` from `hyperscaler_diversified`; FMCG (`BRITANNIA.NS`, `GODREJCP.NS`, `ITC.NS`, `NESTLEIND.NS`, `PG`, `CL`, `NESN.SW`) separates `indian_fmcg` from `global_fmcg`. Missing `NESTLEIND.NS` FY2026 data is preserved as `NaN` (not fabricated). |
| **F6-10** | Incorrect / Inconsistent | **Low** | FMCG Peer FX Translation (`run_hul_pipeline.py:51-57, 94`) | `_build_fmcg_peers` translates both `FY2025` and `FY2026` peer income-statement flows using a single latest spot `DEXINUS` rate (`92.91`) and hardcodes a `1.0 / 0.88` CHF fallback rather than period-specific annual average FX rates. |
| **F6-11** | Verified & Correct | Informational | `erp_core/business_models/*.py` | Zero company ticker hardcoding (`MSFT`, `HINDUNILVR`, `NKE`, `ADS.DE` absent); universal vs business-model engines cleanly separated; VPM `compute_vpm_revenue_bridge` returns `unavailable` when undisclosed. |
| **F6-12** | Verified & Correct | Informational | Cross-Industry Validation (`cross_industry_comparison.csv`) | All 4-company figures (`NKE`, `ADS.DE`, `MSFT`, `HINDUNILVR.NS`) reconcile to underlying outputs; asynchronous FYEs, accounting bases, and `PROVISIONAL` flags on `ADS` and `HUL` DCFs are explicitly documented; non-comparable metrics (`EBITDA Margin`, `FCF Margin`) are flagged `NOT directly comparable`. |
| **F6-13** | Verified & Correct | Informational | Frozen Phases 1–5 Integrity | All 50 existing Phases 1–5 tests pass; frozen `erp_core/` modules, `config/NKE.yaml`, `config/ADS.yaml`, and `data/processed/nke/` remain intact. *(Note: repository is not yet committed to git, so `git diff` is empty across untracked files.)* |

---

## 1. Detailed Findings by Category

### Category 1: Verified and Correct
- **F6-01 (Microsoft Core Financials & Valuation):**
  - Evidence: `data/processed/msft/canonical_annual_history.csv`, `tech_economics.csv`, `valuation/dcf_summary.csv`.
  - Independent check (FY2026): `GP ($225,465M) - SGA_tot ($70,228M) = EBIT ($155,237M)` (`diff = 0.0`); `Assets ($758,376M) - Liabilities ($315,989M) - Equity ($442,387M) = 0.0`; `CapEx = $115,948M`; `SBC = $12,405M`; `RPO = $684,000M`; `Contract Liabilities = $75,712M`; `Net Debt = -$36,549M`.
  - Reverse-DCF check: `implied_terminal_growth(484.52, base_fcff, 0.091418)` = `4.6214%` (matches `valuation_report.md`).
- **F6-04 (HUL Consolidated Ind AS Scaling & Working Capital):**
  - Evidence: `data/external/industry/HINDUNILVR_NS_*.csv` (`2026-03-31`) vs `data/processed/hindunilvr/fmcg_economics.csv`.
  - Hand calculation (FY2026, INR M): `DSO = (33,790 / 637,630) * 365 = 19.34d`; `DIO = (47,890 / 328,360) * 365 = 53.23d`; `DPO = (133,250 / 328,360) * 365 = 148.12d`; `CCC = 19.34 + 53.23 - 148.12 = -75.54d`.
- **F6-08 (HUL Ind AS 116 Lease Consistency):** `da_pct` (`2.3%→2.2%`) and `capex_pct` (`2.2%→2.1%`) align closely, and `₹14,780M` lease liabilities are included in `net_debt = -₹69,310M`.
- **F6-09 (Peer Benchmarking Execution & Sub-Group Separation):** Tech (`GOOGL`, `AMZN`, `ORCL`, `CRM`, `ADBE`) and FMCG (`BRITANNIA.NS`, `GODREJCP.NS`, `ITC.NS`, `NESTLEIND.NS`, `PG`, `CL`, `NESN.SW`) outputs exist with `peer_group`, `accounting_basis`, `period_end`, and `comparability_flag` columns.
- **F6-11 (Business-Model Architecture):** Zero ticker hardcoding in `erp_core/business_models/`; clean separation of universal vs sector logic.
- **F6-12 (Cross-Industry Comparison):** All values in `data/processed/cross_industry/cross_industry_comparison.csv` match source files; non-comparable rows (`EBITDA Margin`, `FCF Margin`) carry explicit caveats.
- **F6-13 (Frozen Phase Integrity):** `56/56` pytest suite passes (`50` Phases 1–5 tests + `6` Phase 6 tests).

### Category 2: Correct but Provisional
- **F6-07 (HUL WACC & DCF Valuation):**
  - WACC (`12.32%`: `7.38% + 0.7632 * 6.50% = 12.34%` Ke, `99.69%` equity weight) and Base Gordon DCF (`₹946.80/sh`, `PV(FCFF) = ₹523,451.4M`, `PV(TV) = ₹1,631,832.0M`, `EV = ₹2,155,283.5M`, `Equity = ₹2,224,593.5M`) reconstruct identically.
  - **Reconciliation vs Market (`₹2,052.50/sh`):** Single-stage Gordon DCF at `12.32%` WACC requires `g ≈ 9.35%` perpetual nominal INR growth to reach `₹2,052.50` (`g = 9.0%` yields `₹1,841.71/sh`). Thus the gap reflects single-stage perpetual-growth vs market-implied multi-decade high-RONIC compounding, not a formula error.
  - **Remediation:** Source Damodaran India ERP (`6.50%`) from a versioned CSV/table and document HUL's 2-stage duration sensitivity.

### Category 3: Incorrect or Inconsistent
- **F6-05 (High — HUL FY2026 Discontinued Operations Mixed into Net Income):**
  - Location: `src/fundamentals/hul_normalization.py:40`
  - Evidence: `LINE_MAP["net_income"] = ("inc", ["Net Income", "Net Income Continuous Operations"])` ingested `₹150,400.0M` (`Net Income`) instead of `₹106,520.0M` (`Net Income Continuous Operations`), including `₹44,070.0M` of `Net Income Discontinuous Operations`.
  - Impact: Overstates FY2026 `ROE` (`30.65%` vs `~21.8%` continuing) and understates `CFO / Net Income` (`0.73x` vs `1.03x`) and `dividend_payout_ratio` (`67.3%` vs `95.0%`). Forecast `EBIT`/`NOPAT`/`FCFF` is unaffected.
  - Remediation: Reverse priority in `LINE_MAP["net_income"]` to `["Net Income Continuous Operations", "Net Income"]` and track discontinued operations separately.
- **F6-03 (Medium — MSFT R&D Capitalization Bridge ROIC Denominator Mismatch):**
  - Location: `erp_core/business_models/technology.py:150-156`
  - Evidence: `rd_capitalization_reconciliation.csv` uses year-end invested capital (`reported_roic = 30.83%`), while `performance_ratios.csv` uses average invested capital (`35.86%`).
  - Remediation: Parameterize `ic_basis="average" | "year_end"` in `compute_rd_capitalization_adjustment` to match `erp_core.performance`.
- **F6-10 (Low — FMCG Peer FX Translation Uses Latest Spot Rate Across Multiple Years):**
  - Location: `src/pipeline/run_hul_pipeline.py:51-57, 94`
  - Remediation: Apply fiscal-year-specific annual average `DEXINUS` / `DEXSZUS` rates per peer `fiscal_year`.

### Category 4: Unverified due to Missing Evidence
- **F6-06 (Medium — HUL Annual Report Cross-Verification):**
  - Location: `src/fundamentals/hul_normalization.py:70-75`
  - Evidence: HUL statements rely solely on `yfinance` without an `ifrs_official_verification.csv`-style cross-check against HUL's BSE/NSE Annual Report PDF (`FY2023–FY2026`).
  - Remediation: Add an official HUL Annual Report verification CSV (`data/external/industry/ind_as_official_verification.csv`) covering Revenue, EBIT, Continuing PAT, CFO, CapEx, and Lease Liabilities.

### Category 5: Recommended Future Improvements
- **F6-02 (Medium — Microsoft 10-K Segment Filing-Note Adapter):**
  - Evidence: Verified directly in Microsoft's official FY2026 10-K (`0001193125-26-323660`, `FilingSummary.xml` → `R107.htm` & `R85.htm`):
    - **Productivity and Business Processes:** FY2026 Revenue `$139,996M`, Cost of revenue `$25,017M`, OpEx `$31,100M`, Unearned rev `$57,936M`.
    - **Intelligent Cloud:** FY2026 Revenue `$137,791M`, Cost of revenue `$57,876M`, OpEx `$22,943M`, Unearned rev `$14,942M`.
    - **More Personal Computing:** FY2026 Revenue `$54,052M`, Cost of revenue `$23,481M`, OpEx `$16,185M`, Unearned rev `$2,834M`.
    - Exact sum = `$331,839M` (`100%` match to consolidated FY2026 revenue).
  - Remediation: Build an SEC `FilingSummary.xml` / `R*.htm` iXBRL segment-note extractor so future tech pipelines ingest official segment revenue, operating income, and unearned revenue directly.

---

## 3. Remediation Closure Status (Post-Audit Sprint, 2026-12-04)

| Finding ID | Remediation Classification | Evidence of Action |
|---|---|---|
| **F6-01, F6-04, F6-08, F6-09, F6-11, F6-12, F6-13** | **Resolved / Verified** | Verified across `61/61` passing tests; Phases 1–5 untouched. |
| **F6-05 (HUL Discontinued Ops in NI)** | **Resolved** | `src/fundamentals/hul_normalization.py` now prioritizes `Net Income Continuous Operations` (`₹106,520M`) while preserving `total_net_income_reported` (`₹150,400M`) and `discontinued_operations_net_income` (`₹44,070M`) separately; FY2026 `ROE` = `21.71%`, `CFO/NI` = `1.0326x`. |
| **F6-06 (HUL Official Annual Report Verification)** | **Partially resolved** | Created `data/external/industry/hul_official_verification.csv` and `hul_annual_report_reconciliation.csv` reconciling FY2023–FY2026 Revenue & PAT against HUL Consolidated Annual Reports (`FY26 Revenue diff = 0.0`); unverified BS/CF lines explicitly marked `unverified_official_pdf_unavailable`. |
| **F6-03 (MSFT ROIC Denominator)** | **Resolved** | `erp_core/business_models/technology.py` now explicitly labels `reported_roic_year_end_ic` (`30.83%`) alongside `reported_roic_avg_ic` (`35.86%`). |
| **F6-10 (HUL Peer FX Annual Averaging)** | **Resolved** | `erp_core/business_models/common.py` and `run_hul_pipeline.py` now apply `fy_annual_avg` FX to flows and `period_end` FX to balance-sheet stocks. |
| **F6-07 (HUL Provisional DCF)** | **Accepted limitation** | `PROVISIONAL_INDIA_ERP_AND_VPM` label preserved in `dcf_summary.csv`, `valuation_report.md`, and cross-industry outputs. |
| **F6-02 (MSFT 10-K Segment Filing-Note Adapter)** | **Accepted limitation** | Documented as `unavailable_in_companyfacts_json`; deferred as an enhancement outside this remediation sprint. |
| **Revised Criterion: Banking Valuation (`JPM`)** | **Resolved** | Implemented `erp_core/banking/` + `jpm_normalization.py` + `run_jpm_pipeline.py` (`$264.25/sh` Residual Income, `2.08x P/BV`). |

| Scope | Signoff Status | Rationale |
|---|---|---|
| **Architecture Signoff** | **SIGNED OFF** | Clean 5-layer separation; zero company hardcoding in `erp_core/business_models/`; `56/56` tests pass; Phases 1–5 untouched. |
| **Microsoft (`MSFT`) Financial Signoff** | **SIGNED OFF (with Segment Note Enhancement Recommended)** | Official SEC `CIK0000789019` numbers, SBC/FCF, RPO, WACC, and DCF reconcile exactly; segment splits documented as `unavailable_in_companyfacts_json` pending `R107.htm` adapter. |
| **HUL (`HINDUNILVR.NS`) Financial Signoff** | **PROVISIONAL — REMEDIATION REQUIRED** | `F6-05` (`₹44,070M` discontinued operations in FY2026 Net Income), `F6-06` (no official Annual Report PDF verification table yet), and `F6-07` (provisional `6.50%` India ERP & VPM inputs). |
| **Peer Benchmarking Signoff** | **SIGNED OFF (with Minor FX Note)** | Clean group separation (`direct_cloud_software` vs `hyperscaler_diversified`; `indian_fmcg` vs `global_fmcg`), no fabricated missing values; minor spot-FX improvement (`F6-10`). |
| **Cross-Industry Validation Signoff** | **SIGNED OFF** | Accurately preserves accounting, currency, FYE, and `PROVISIONAL` caveats across `NKE`, `ADS.DE`, `MSFT`, `HINDUNILVR.NS`. |
| **Overall Phase 6 Signoff** | **IMPLEMENTED — CONDITIONAL / PROVISIONAL** | Architecture, Microsoft, Peer Benchmarking, and Cross-Industry Validation pass; final unconditional signoff awaits HUL continuing-NI fix (`F6-05`) and official HUL Annual Report verification (`F6-06`). |
