# Phase 3 Independent Quantitative & Financial Methodology Audit
## Nike (NKE) — Market Intelligence Module (`as_of: 2026-11-20`)

**Audit Date:** 2026-11-25  
**Scope:** Independent verification of Phase 3 source code (`erp_core/market_intel.py`, `erp_core/event_study.py`, `erp_core/macro.py`, `src/market_intelligence/build_market_intelligence.py`), generated CSVs/report in `data/processed/nke/market_intelligence/`, raw cached data (`data/raw/prices/`, `data/raw/macro/`, `data/raw/nike_submissions.json`), and `tests/test_core.py` (23 tests).  
**Constraint Observed:** Zero existing code or outputs modified during this audit.

---

## Executive Summary

| Audit Area | Verdict | Key Finding |
|---|---|---|
| 1. Historical Returns & Splits | **PASS** (1 minor **WARNING**) | `+0.0298%` ann. total return (`+0.384%` cum.) and Dec 2015 2-for-1 split verified exactly; minor annualization convention mismatch (`252/n` vs `365.25`). |
| 2. Drawdown Analysis | **PASS** | `-79.67497%` max drawdown (`2021-11-05` to `2026-11-20`, `1,841` days, unrecovered) reproduced identically. |
| 3. Risk Metrics & Beta | **PASS** (1 **WARNING**) | Time-varying Sharpe (`0.0931`), Sortino (`0.1322`), Downside Dev (`21.68%`), Treynor (`-0.0185`), and Phase 1 beta (`1.0195` / `1.0131`) reproduced identically. Arithmetic vs geometric return numerator creates sign divergence between Sharpe/Sortino (`+`) and Treynor (`-`). |
| 4. Macroeconomic Analysis | **WARNING** | Raw correlations reproduced (`DTWEXBGS r=-0.324`, `DEXCHUS r=-0.321`, `DGS10 r=-0.209`). Benjamini-Hochberg FDR (`m=45`) shows only `DTWEXBGS`, `DEXCHUS`, and `CPIAUCSL (lag 3)` survive 5% FDR; `DGS10/DGS2/RSCCAS/PCOTTINDUSDM` do **not**. |
| 5. Event Studies & SUE | **FAIL** (SUE Q4 matching) / **PASS** (CAR math) | CAR math reproduced identically (`2024-10-02` `CAR[-1,+1] = -6.5038%`). However, **11 Q4 earnings events (and 4 supplemental 8-Ks)** were silently dropped from SUE (`41` vs `56`) because `nike_normalized_financial_facts.csv` has no `Q4` `filed_date` row for `eps_diluted`. |
| 6. Data Integrity | **PASS** | `2026-11-20` `as_of` verified (`Close = $32.9200`, `Vol = 32.0M`); `2026-11-23` partial intraday bar (`Vol = 7.09M`, ~29% of avg) properly excluded. |
| 7. Testing Audit | **WARNING** | Existing 23 tests validate core math well, but lack edge-case tests for overlapping-event `[-5,+5]` exclusion, `< 100` obs failure path, `is_return=True` drawdown, and Q4 SUE matching. |

---

## 1. Historical Returns

### 1.1 Total Return, Price Return & CAGR Reconciliation
- **Relevant Files:** `erp_core/market_intel.py` (`risk_metrics`, `check_dividend_yield_consistency`), `data/processed/nke/market_intelligence/performance_summary.csv`, `dividend_yield_check.csv`, `data/raw/prices/NKE_20261125.csv`.
- **Calculation:**
  - Sample: `2014-01-02` to `2026-11-20` (`3,242` price observations, `n = 3,241` daily returns, `12.8816` calendar years).
  - `Adj Close`: `32.7939` (`2014-01-02`) → `32.9200` (`2026-11-20`).
  - `Close` (split-adjusted, ex-dividend): `39.1200` (`2014-01-02`) → `32.9200` (`2026-11-20`).
  - Cumulative Total Return = `32.9200 / 32.7939 - 1 = +0.3844%`.
  - Cumulative Price Return = `32.9200 / 39.1200 - 1 = -15.8487%`.
  - Annualized Total Return (`252 / 3241` trading-day convention) = `(1.00384449)^(252/3241) - 1 = +0.029839%` (**`0.03%`**).
  - Annualized Total Return (`365.25` calendar-day convention) = `(1.00384449)^(1/12.8816) - 1 = +0.029792%`.
  - Annualized Price Return (`365.25`) = `-1.3306%`; Implied Dividend Yield = `+0.0298% - (-1.3306%) = +1.3604%/yr`.
- **Expected vs Observed:** Expected `+0.0298%` (`+0.03%`); Observed in `performance_summary.csv` = `0.0003` (`0.03%`), `cum_total_return = 0.0038` (`0.38%`).
- **Verdict:** **PASS** — `0.03%` annualized return is exact (12.9 years of flat round-trip total return after the 2021–2026 `-79.7%` drawdown erased all 2014–2021 gains).

### 1.2 Split Adjustment Verification
- **Relevant Files:** `data/raw/prices/NKE_20261125.csv`.
- **Calculation:** Checked around Nike's 2-for-1 stock split (`2015-12-24`): `Close` on `2015-12-23` = `64.355`, `2015-12-24` = `63.180`, `2015-12-28` = `63.810` (`Adj Close`: `55.186` → `54.178` → `54.718`).
- **Expected vs Observed:** Smooth series with no `-50%` split discontinuity.
- **Verdict:** **PASS**.

### 1.3 Annualization Convention Consistency
- **Relevant Files:** `erp_core/market_intel.py` (`risk_metrics` uses `252 / n_obs`; `check_dividend_yield_consistency` uses `days / 365.25`).
- **Expected vs Observed:** Difference is `0.00005%` on NKE (`12.861` trading yrs vs `12.882` calendar yrs), negligible here but inconsistent across functions.
- **Verdict:** **WARNING** — Standardize or explicitly label trading-day vs calendar-year annualization.

---

## 2. Drawdown Analysis

- **Relevant Files:** `erp_core/market_intel.py` (`drawdown_table`), `data/processed/nke/market_intelligence/drawdown_analysis.csv`.
- **Calculation:** On `NKE` `Adj Close` (`2014-01-02` to `2026-11-20`), running cumulative maximum peaks on `2021-11-05` at `161.9678`, and reaches sample minimum drawdown on `2026-11-20` at `32.9200`:
  $$\text{Max DD} = \frac{32.9200}{161.9678} - 1 = -0.79674974 \text{ (-79.675\%)}$$
  Duration from `2021-11-05` to `2026-11-20` = `1,841` calendar days; `recovered = False`.
- **Expected vs Observed:** Observed in `drawdown_analysis.csv` row 1: `depth = -0.79674970`, `peak_date = 2021-11-05`, `trough_date = 2026-11-20`, `total_duration_days = 1841`, `recovered = False`.
- **Verdict:** **PASS** — Exact match and consistent `Adj Close` usage.

---

## 3. Risk Metrics

- **Relevant Files:** `erp_core/market_intel.py` (`risk_metrics`, `downside_deviation`), `erp_core/market_data.py` (`estimate_beta`), `data/processed/nke/market_intelligence/risk_metrics.csv`, `data/processed/nke/run_metadata.json`.
- **Independent Reproduction (Full Window 2014–2026, `NKE`):**
  - Time-varying `DTB3` daily Rf (`mean_ann_rf = 1.9345%`):
    - **Sharpe (TV):** Expected `0.093114` vs Observed `0.0931` (**PASS**).
    - **Downside Deviation (`MAR = daily DTB3`, all obs):** Expected `0.216762` vs Observed `0.2168` (**PASS**).
    - **Sortino (TV):** Expected `0.132159` vs Observed `0.1322` (**PASS**).
    - **Treynor (TV):** Expected `(0.0003 - 0.019345) / 1.0290 = -0.018509` vs Observed `-0.0185` (**PASS**).
  - **Phase 1 Beta Reconciliation:** `beta_raw = 1.019479`, `beta_blume = 1.013051` (`n = 260` weekly `W-FRI` obs, `2021-01-01` to `2026-11-20`), enforced by `assert` in `build_market_intelligence.py`. (**PASS**).
- **Methodology Qualification (Arithmetic vs Geometric Numerator):**
  - `risk_metrics()` computes Sharpe and Sortino using *arithmetic* mean excess return (`ex.mean() * 252 = +2.86%` before Rf), whereas Treynor uses *compound* `ann_return` (`+0.03%`). Because NKE's `30.76%` volatility creates `~4.7%` variance drag (`0.5 * sigma^2`), Sharpe (`+0.093`) and Sortino (`+0.132`) are positive while Treynor (`-0.0185`) is negative.
- **Verdict:** **PASS** on implementation; **WARNING** to document the arithmetic-vs-geometric numerator distinction in `risk_metrics.csv` / report.

---

## 4. Macroeconomic Analysis & Benjamini-Hochberg FDR

- **Relevant Files:** `erp_core/macro.py`, `data/processed/nke/market_intelligence/macro_sensitivity.csv`.
- **Stationarity & Alignment:** All 15 series are stationary monthly changes (`diff` for rates/spreads/sentiment; `pct_change` for CPI/PCE/Retail/FX/commodities) aligned to month-end (`ME`) with pre-specified lags `{0, 1, 3}` and publication-lag shifting. (**PASS**).
- **Benjamini-Hochberg False Discovery Rate (FDR) Correction (`m = 45` contemporaneous hypotheses = 15 series × 3 lags):**

| Indicator | Lag (mo) | n | Pearson r | Raw p-value | BH q-value (m=45) | Survives 5% FDR? |
|---|---:|---:|---:|---:|---:|---|
| `DTWEXBGS` (Broad USD) | 0 | 153 | -0.3236 | 0.000045 | **0.0012** | **Yes** (1% FDR) |
| `DEXCHUS` (CNY/USD) | 0 | 153 | -0.3207 | 0.000053 | **0.0012** | **Yes** (1% FDR) |
| `CPIAUCSL` (US CPI) | 3 | 152 | -0.2618 | 0.001120 | **0.0168** | **Yes** (5% FDR) |
| `DGS10` (10Y Yield) | 0 | 153 | -0.2094 | 0.009396 | **0.1057** | **No** (passes lag-0 `q=0.047`, fails `m=45`) |
| `RSCCAS` (Apparel Retail) | 3 | 153 | +0.1920 | 0.017444 | **0.1570** | **No** |
| `DGS2` (2Y Yield) | 0 | 153 | -0.1829 | 0.023656 | **0.1774** | **No** |
| `CPILFESL` (Core CPI) | 3 | 152 | -0.1778 | 0.028422 | **0.1827** | **No** |
| `PCOTTINDUSDM` (Cotton) | 1 | 152 | -0.1625 | 0.045439 | **0.2427** | **No** |

- **Statistical Association vs Economic Significance:**
  - `DTWEXBGS` and `DEXCHUS` (`r ≈ -0.32`, `R² ≈ 10.4%`) are collinear expressions of a single factor (broad USD strength) and represent contemporaneous co-movement (risk-off USD rallies coinciding with equity selloffs), **not** standalone causal proof.
  - `DGS10` (`q = 0.106` across 45 tests), `DGS2`, `RSCCAS`, and `PCOTTINDUSDM` fail 5% BH FDR and should not be cited as statistically robust predictors.
- **Verdict:** **WARNING** — Add BH-adjusted `q`-values to `macro_sensitivity.csv` and qualify `DGS10`/`DGS2`/`RSCCAS` claims in the report.

---

## 5. Event Studies & SUE Audit

### 5.1 Event Dates, Estimation Window & CAR Reproduction
- **Relevant Files:** `erp_core/event_study.py`, `data/processed/nke/market_intelligence/event_calendar.csv`, `event_study_results.csv`.
- **Independent CAR Check (`2024-10-02`, FY25 Q1 earnings):**
  - Acceptance `2024-10-01 16:15:25 EDT` (`>= 16:00`) → Day 0 = `2024-10-02` (**PASS**).
  - Estimation window `[-250, -30]` excluding `[-5, +5]` of `2024-09-20` (and other earnings) yields `n_est = 185` obs (observed: `185`).
  - Independent `CAR[-1, +1]` = **`-0.065038`** vs Observed = **`-0.065038`** (**PASS**).

### 5.2 Why 56 Item 2.02 Events vs 41 SUE Observations (ROOT CAUSE IDENTIFIED)
- **Relevant Files:** `src/market_intelligence/build_market_intelligence.py` (lines 460–486), `data/processed/nike_normalized_financial_facts.csv`.
- **Observed Discrepancy:** `event_calendar.csv` has `56` NKE Item 2.02 events, but only `41` have a non-null `sue` (`15` missing).
- **Root Cause:**
  1. `q_dates` filtered `nike_normalized_financial_facts.csv` for `fiscal_period != "FY"` to obtain `filed_date`. Because **Q4 `eps_diluted` is derived from `FY - (Q1+Q2+Q3)` and has no `Q4` row in `nike_normalized_financial_facts.csv`**, `filed_date` for all Q4s is `NaN`. Consequently, **all 11 Q4 earnings events (FY2016–FY2026) were silently dropped from SUE analysis**!
  2. The remaining **4 missing SUEs** (`2016-07-05`, `2017-07-05`, `2018-07-03`, `2026-06-23`) are non-quarterly supplemental 8-K Item 2.02 filings (e.g., `2026-06-23` was an interim 8-K 7 days before Q4 earnings on `2026-06-30`).
- **Verdict:** **FAIL** on SUE Q4 matching — dropping all 11 Q4 earnings releases introduces seasonal omission bias into the SUE split. Q4 `filed_date` should be pulled from `fiscal_period == "FY"` (10-K filing date), and non-quarterly supplemental Item 2.02 filings should be flagged/separated.

### 5.3 Sample-Size Limitations on Sub-Splits
- **Observed:** `NKE Guidance: lowered` (`n = 7`), `NKE Guidance: maintained` (`n = 5`), `NKE Negative SUE` (`n = 18`).
- **Verdict:** **WARNING** — Parametric t-stats at `n = 5..7` have low statistical power and are sensitive to single-event outliers; non-parametric sign test (`p = 0.125` for `n = 7`) is not significant at 5%.

---

## 6. Data Integrity

- **Relevant Files:** `data/raw/prices/NKE_20261121.csv`, `NKE_20261123.csv`, `NKE_20261125.csv`, `market_source_register.csv`.
- **Verification:**
  - `NKE_20261125.csv` spans `2014-01-02` to `2026-11-20` (`3,242` trading days, 0 duplicates, 0 NaNs).
  - `2026-11-20` `Close = $32.9200` (`Volume = 32,001,800`), matching Phase 1 `$32.92` exactly.
  - `NKE_20261123.csv` contains partial intraday bar `2026-11-23` (`Volume = 7,088,864`, ~29% of 20-day avg `24.38M`), cleanly excluded by `as_of <= 2026-11-20`.
- **Verdict:** **PASS**.

---

## 7. Testing Audit

- **Relevant Files:** `tests/test_core.py` (23 tests).
- **Assessment:** All 9 Phase 3 tests genuinely verify mathematical logic (synthetic `+5%` CAR injection, ET 16:00 mapping, estimation-window corruption check, hand-built drawdown, hand-calc Sortino, Phase 1 beta match, SUE no-lookahead, TV vs constant Rf Sharpe, daily-to-monthly macro alignment).
- **Missing Edge-Case Tests:**
  1. Overlapping-event `[-5, +5]` exclusion inside `[-250, -30]` (currently unverified by unit test).
  2. `min_est_obs = 100` boundary returning `insufficient_est_obs`.
  3. `drawdown_table(..., is_return=True)` code path.
  4. Q4 SUE matching against FY 10-K `filed_date`.
  5. Benjamini-Hochberg FDR calculation.
- **Verdict:** **WARNING** — Add the 5 edge-case tests when applying audit fixes.

---

## Prioritized List of Necessary Corrections

1. **[HIGH — FAIL] Fix Q4 SUE matching (`build_market_intelligence.py`):** Pull `Q4` `filed_date` from `fiscal_period == "FY"` in `nike_normalized_financial_facts.csv` so all 11 Q4 earnings events (`2016–2026`) receive their true seasonal random-walk SUE, and flag non-quarterly supplemental Item 2.02 8-Ks (`2016-07-05`, `2017-07-05`, `2018-07-03`, `2026-06-23`).
2. **[MEDIUM — WARNING] Add Benjamini-Hochberg FDR `q`-values (`erp_core/macro.py` & `macro_sensitivity.csv`):** Compute `bh_q_value` across tested hypotheses and update `market_intelligence_report.md` to reflect that only `DTWEXBGS`, `DEXCHUS`, and `CPIAUCSL (lag 3)` survive 5% FDR across all 45 tests.
3. **[LOW — WARNING] Document Risk-Metric Numerator & Annualization Conventions (`erp_core/market_intel.py` & report):** Note explicitly that Sharpe/Sortino use arithmetic excess return while Treynor uses compound `ann_return`, and align `check_dividend_yield_consistency` / `risk_metrics` annualization documentation.
4. **[LOW — WARNING] Expand Edge-Case Tests (`tests/test_core.py`):** Add unit tests for overlapping-event `[-5, +5]` exclusion, `min_est_obs < 100`, `drawdown_table(is_return=True)`, Q4 SUE matching, and BH FDR.

---

---

## Post-Audit Corrections & Sign-Off Verification (2026-11-25)

All four prioritized audit corrections have been implemented, rebuilt, and independently re-verified:

| Priority | Item | Before | After (Verified) | Status |
|---|---|---|---|---|
| **1 (HIGH)** | Q4 SUE matching & 56-event reconciliation | `56` Item 2.02 filings (incl. `12` supplemental duplicates), `41` SUEs (all `11` Q4s dropped). Neg SUE `n=18`: `-3.29%` (`p=0.042`). | `44` unique quarterly earnings (`100%` SUE matched incl. all Q4s, `0` duplicates) + `12` supplemental 2.02s excluded in `event_reconciliation_56.csv`. Pos SUE `n=24`: `+1.01%`; Neg SUE `n=20`: `-2.53%` (`p=0.178`). | **PASS (RESOLVED)** |
| **2 (MEDIUM)** | Benjamini-Hochberg FDR (`m=45`) | Raw `p_value` only in `macro_sensitivity.csv`; `DGS10/DGS2/RSCCAS` unqualified. | Added `benjamini_hochberg()`, `bh_q_value`, and `fdr_sig_5pct`. Confirmed only `DTWEXBGS` (`q=0.0012`), `DEXCHUS` (`q=0.0012`), and `CPIAUCSL` lag 3 (`q=0.0168`) survive 5% FDR. Causation disclaimer added. | **PASS (RESOLVED)** |
| **3 (LOW)** | Return & annualization documentation | Arithmetic vs geometric numerator nuance undocumented. | Documented in `erp_core/market_intel.py` and `market_intelligence_report.md` (Sharpe/Sortino arithmetic vs Treynor compound; `252/n` vs `365.25`). | **PASS (RESOLVED)** |
| **4 (LOW)** | Edge-case unit tests | 23 tests (missing overlap, `min_est_obs`, `is_return=True`, Q4 SUE, BH FDR). | Added 5 edge-case tests in `tests/test_core.py`. **28/28 tests passing** (`pytest tests/ -v`). | **PASS (RESOLVED)** |

**FINAL AUDIT SIGN-OFF:** **PHASE 3 SIGNED OFF** — All material `FAIL` and `WARNING` findings are resolved, all 28 tests pass, and Phase 1/2 frozen modules remain untouched.
