# Phase 9 — Implementation Plan & Testing Strategy

## 1. Recommended Implementation Sequence

1. **Stage 2 — Core Calendar, Point-in-Time Alignment & Execution Engine:**
   - Implement `config/backtesting.yaml`, `erp_core/backtesting/common.py`, `execution.py`, `evaluation.py`.
   - Enforce `available_date = filing_date + 1 trading day` and `execution_date > signal_date` invariants.
   - Build synthetic leakage unit tests first (TDD).
2. **Stage 3 — Market Efficiency Engine:**
   - Implement `erp_core/backtesting/efficiency.py` and `src/backtesting/run_efficiency_analysis.py`.
   - Run weak-form efficiency, variance-ratio, volatility-clustering, and calendar tests with BH-FDR across all 37 tickers + `_GSPC`/`_IXIC`.
3. **Stage 4 — Factor & Signal Research Engine:**
   - Implement `erp_core/backtesting/factors.py`, `signals.py`, and `src/backtesting/run_factor_research.py` / `run_signal_backtests.py`.
   - Pre-register hypotheses for Momentum, Low-Vol, Quality (Piotroski/ROA), Accruals (Sloan/Beneish), Value, Investment, and exploratory Phase 8 NLP event studies.
4. **Stage 5 — Portfolio Construction, Backtester & Robustness Suite:**
   - Implement `erp_core/backtesting/portfolio.py`, `backtester.py`, `robustness.py`, and `src/backtesting/run_robustness_audit.py` / `build_backtesting_suite.py`.
   - Run IS (`2019–2022`) vs OOS (`2023–2026`) walk-forward, `0/10/25/50 bps` cost sweeps, sector neutralization checks, and survivorship-haircut sensitivity.
5. **Stage 6 — Testing, Documentation & Independent Audit:**
   - Complete all Phase 9 unit, integration, and synthetic look-ahead-leakage tests; verify 0 regressions on Phases 1–8 (`96/96`); produce final Phase 9 audit and handover docs.

---

## 2. Proposed Output Schemas (`data/processed/backtesting/`)
- `efficiency_test_results.csv` (ticker, frequency, test_name, statistic, p_value, bh_q_value, conclusion)
- `pit_factor_panel.parquet` (date, ticker, factor_name, factor_value, source_filing_date, available_date)
- `backtest_equity_curves.parquet` (date, strategy_id, gross_return, net_return, benchmark_return, turnover, gross_exposure)
- `backtest_performance_summary.csv` (strategy_id, sample_split, cost_bps, cagr, vol, sharpe, sortino, max_dd, calmar, ir, alpha, beta, alpha_tstat, bh_q_value, avg_turnover)
- `robustness_audit_report.csv` (strategy_id, is_sharpe, oos_sharpe, cost_breakeven_bps, survivorship_haircut_cagr, leakage_check_passed)

---

## 3. Testing Strategy (To Be Implemented in Stage 2–6)
1. **Point-in-Time & Anti-Leakage Tests:** Inject a synthetic `10-K` with `period_end = 2024-12-31` and `filing_date = 2025-02-20`; assert the signal is **unavailable** on `2025-02-20` and **available** only starting `2025-02-21` (`+1 trading day`), and assert same-day close execution is rejected.
2. **Deliberate Future-Information Leakage Detector:** Pass a synthetically shifted `t+1` return column into the robustness validator and assert the engine flags look-ahead leakage.
3. **Corporate Action & Return Correctness:** Hand-verified split + dividend `Adj Close` return calculations against `data/raw/splits/` (e.g., `NVDA` 10-for-1, `AAPL` 4-for-1).
4. **Transaction Cost & Turnover Accounting:** Exact arithmetic test confirming `net_return = gross_return - (one_way_turnover * cost_bps / 10000)` and borrow-cost deduction on short legs.
5. **Out-of-Sample & Reproducibility:** Deterministic seed + identical outputs across repeated runs; IS parameter selection isolated from OOS evaluation.

---

## 4. Dependencies & Technical Risks
- **Dependencies:** All required packages (`pandas`, `numpy`, `scipy`, `pyarrow`, `yaml`) are already installed in `.venv` (no new ML/DL dependencies required; `statsmodels` is optional and standard econometric tests like Ljung-Box, Lo-MacKinlay VR, and Newey-West OLS can be implemented cleanly with `numpy`/`scipy`).
- **Key Risks:** Small `N = 37` cross-section, survivor-only universe, and annual-only fundamental frequency. These are controlled through tercile/quartile sizing, explicit survivor-universe disclaimers, BH-FDR correction, and conservative `filing_date + 1 trading day` execution rules.
