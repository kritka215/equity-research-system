# Phase 3 Handover — Market Intelligence
## Nike (NKE) | As-Of Date: 2026-11-20

**Completed:** 2026-11-25  
**Phase 1 Status:** Frozen & Signed Off  
**Phase 2 Status:** Frozen & Signed Off  
**Phase 3 Status:** COMPLETE & AUDIT SIGNED OFF (28/28 tests passing)

---

## 1. Architecture & Files Created/Modified

All reusable quantitative logic lives in three new company-agnostic modules inside `erp_core/`, leaving all frozen Phase 1/2 modules untouched:

| File | Action | Role |
|---|---|---|
| `erp_core/market_intel.py` | Created | Validation, alignment, dividend check, rolling returns, time-varying rf Sharpe/Sortino/Treynor, drawdown episodes, rolling beta, benchmark capture |
| `erp_core/event_study.py` | Created | SEC 8-K Item 2.02 ET-16:00 Day-0 mapping, `[-250,-30]` market model (excluding other events' `[-5,+5]`), MAR robustness, t-test & sign test, strictly prior SUE |
| `erp_core/macro.py` | Created | Cached FRED ingestion with retry/backoff, `DTB3` daily rf series, monthly alignment, pre-specified lag `{0,1,3}` correlations |
| `src/market_intelligence/build_market_intelligence.py` | Created | Thin NKE orchestration script reading `config/NKE.yaml` |
| `config/NKE.yaml` | Modified | Added `as_of`, `history_start`, `peers_cik`, `macro_series`, `guidance_events`, `non_earnings_events` |
| `tests/test_core.py` | Modified | Added 9 Phase 3 tests (23/23 total passing) |
| `docs/CHANGELOG.md` | Created | Project changelog |
| `docs/PHASE_3_HANDOVER.md` | Created | This handover document |

---

## 2. Data Sources, Pinning & Reconciliation

- **Pinned `as_of` Date:** `2026-11-20` (last complete NYSE trading day; intraday partial bar on `2026-11-23` excluded).
- **Price Reconciliation:** Cached `NKE` unadjusted `Close` on `2026-11-20` is **$32.9200** (`32.919998`), matching Phase 1 (`$32.92`) exactly.
- **Common History:** `2014-01-02` to `2026-11-20` (`3,242` trading days) for `NKE`, `^GSPC`, `XLY`, `XRT`, `LULU`, `DECK`, `COLM`, `UAA`, `VFC`.
- **FRED Macro Series:** 15 series downloaded and cached in `data/raw/macro/`. Note: `PCOTTINDUSD` returned 404 on FRED and was resolved to `PCOTTINDUSDM` (monthly global cotton price).
- **Limitations Documented:** `yfinance` unofficial API; survivorship bias in peer selection; `UAA` 2016 share-class split; `XLY` concentration in `AMZN`/`TSLA`; FRED current-vintage revisions (not real-time ALFRED); absence of commercial consensus EPS estimates.

---

## 3. Key Quantitative Findings

### Historical Performance & Risk (2014–2026 Full vs 2021–2026 5Y)
- **NKE Full (2014–2026):** Annualized total return **+0.03%**, volatility **30.76%**, max drawdown **-79.67%** (Nov 2021 peak `$161.97` to `$32.92` on `2026-11-20`, unrecovered `1,841` calendar days).
- **NKE 5Y (2021–2026):** Annualized total return **-20.69%**, volatility **35.04%**, Sharpe (time-varying `DTB3`) **-0.577** vs constant `5.04%` Rf **-0.625**, Sortino **-0.783**.
- **Phase 1 Beta Exact Reconciliation:** `beta_raw = 1.0195` (95% CI `[0.7963, 1.2427]`), `beta_blume = 1.0131` — verified programmatically against `run_metadata.json`.
- **Beta 95% CI → WACC → DCF Sensitivity:** Low beta (`0.7963` raw / `0.8635` Blume) -> WACC `8.22%` -> **$48.63/sh**; Point (`1.0195` / `1.0131`) -> WACC `8.79%` -> **$44.25/sh**; High (`1.2427` / `1.1626`) -> WACC `9.36%` -> **$40.60/sh**.

### Macroeconomic Sensitivity (Monthly Changes, n = 152–153)
- Across all `m = 45` contemporaneous hypotheses (15 series × 3 lags), **3 survive 5% Benjamini-Hochberg FDR**: Broad USD Index `DTWEXBGS` (`r = -0.324`, `p = 0.000045`, `q = 0.0012`), CNY/USD `DEXCHUS` (`r = -0.321`, `p = 0.000053`, `q = 0.0012`), and `CPIAUCSL` lag 3 (`r = -0.262`, `p = 0.00112`, `q = 0.0168`). `DGS10` (`p = 0.0094`, `q = 0.106`) does not survive 5% FDR across the full family. Associations only; not causal.

### Event Studies (SEC 8-K Item 2.02, ET 16:00 Rule)
- **56-Event Reconciliation (`event_reconciliation_56.csv`):** `44` unique quarterly earnings announcements (`100%` matched 1-to-1 to SUE including all Q4s, `0` duplicates) + `12` supplemental Item 2.02 filings excluded (`2015–2018` secondary 8-Ks + `2026-06-23` combined 5.02/7.01).
- **NKE Earnings (`n = 44`):** Mean `CAR[-1,+1] = -0.60%` (`t = -0.49`, `p = 0.63`), share positive `45.5%`. Nike-only `n` is too small for strong inference.
- **Pooled Peer Panel (`n = 213`):** Mean `CAR[-1,+1] = -0.02%` (`t = -0.03`, `p = 0.97`); pre-event drift `CAR[-10,-2] = +0.86%` (`t = 2.40`, `p = 0.017`).
- **NKE SUE Split (strictly prior data, Q4-inclusive):** Positive SUE (`n = 24`) `CAR[-1,+1] = +1.01%` (`p = 0.53`); Negative SUE (`n = 20`) `CAR[-1,+1] = -2.53%` (`p = 0.178`).
- **NKE Guidance Split:** Lowered guidance (`n = 7`) `CAR[-1,+1] = -6.58%` (`p = 0.064`), `CAR[+2,+10] = -4.14%` (`p = 0.046`).
- **Non-Earnings (Descriptive only):** CEO Transition (`2024-09-20`): Day 0 `+6.84%` (AR `+7.20%`); Reciprocal Tariff (`2025-04-03`): Day 0 `-14.44%` (AR `-11.26%`); Tariff Pause (`2025-04-09`): Day 0 `+11.36%` (AR `+5.99%`).

---

## 4. Complete vs Not Complete

- **Complete:** All 6 Workstreams (A–F), all 20 CSVs (incl. `event_reconciliation_56.csv`) + 8 PNG charts + `market_intelligence_report.md` in `data/processed/nke/market_intelligence/`, source register, changelog, audit report, handover doc, and 28/28 passing tests.
- **Not Started (Out of Scope):** Phases 4–8 (Industry research, NLP, investment research engine, dashboard, productionization).

---

## 5. Reproduction Commands

```powershell
cd c:\Users\GUDIA\Downloads\equity-research-system
.\.venv\Scripts\python.exe src\market_intelligence\build_market_intelligence.py
.\.venv\Scripts\python.exe -m pytest tests/ -v
```
