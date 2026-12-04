# Phase 9 — Market Efficiency & Backtesting Engine: Architecture & Data Audit

## 1. Existing Reusable Infrastructure

Phase 9 will reuse existing platform engines rather than duplicating logic:

| Existing Module | Reusable Capabilities | Phase 9 Reuse Role |
|---|---|---|
| [erp_core/market_data.py](file:///c:/Users/GUDIA/Downloads/equity-research-system/erp_core/market_data.py) | `get_prices()`, `to_returns()`, `estimate_beta()`, `get_risk_free()`, `performance_stats()` | Price cache loading (`data/raw/prices/`), return series, beta, basic risk-free lookup |
| [erp_core/market_intel.py](file:///c:/Users/GUDIA/Downloads/equity-research-system/erp_core/market_intel.py) | `validate_price_df()`, `align_price_panel()`, `compute_returns_panel()`, `check_dividend_yield_consistency()`, `downside_deviation()`, `risk_metrics()`, `drawdown_table()`, `rolling_beta()`, `benchmark_comparison_metrics()` | Multi-ticker price alignment, total-return (`Adj Close`) vs price-return (`Close`) checks, Sharpe/Sortino/drawdown/IR/alpha/beta |
| [erp_core/macro.py](file:///c:/Users/GUDIA/Downloads/equity-research-system/erp_core/macro.py) | `fetch_fred_series()`, `build_daily_rf_series()`, `align_and_transform_macro()`, `benjamini_hochberg()` | Time-varying daily risk-free rate (`DGS3MO`/`DGS10`), Benjamini-Hochberg FDR multiple-testing correction |
| [erp_core/event_study.py](file:///c:/Users/GUDIA/Downloads/equity-research-system/erp_core/event_study.py) | `map_acceptance_to_day0()`, `run_event_study()`, `aggregate_event_stats()` | After-close filing timestamp mapping to next trading day (`Day 0`), abnormal return & CAR event studies |
| [erp_core/performance.py](file:///c:/Users/GUDIA/Downloads/equity-research-system/erp_core/performance.py) | `ratios()`, `dupont()`, `growth()`, `cash_flow_quality()` | Fundamental ratio helpers |
| [config/forensic_universe.yaml](file:///c:/Users/GUDIA/Downloads/equity-research-system/config/forensic_universe.yaml) | 37 US non-financial companies (`ticker`, `cik`, `sector`, `altman_type`) | Baseline company-agnostic universe metadata |

---

## 2. Available Data Inventory & Coverage Audit

### A. Market Prices & Corporate Actions (`data/raw/prices/`, `data/raw/splits/`)
- **Equity Universe Coverage:** **37/37** Phase 7 companies present in `data/raw/prices/`.
  - **Date Range:** `2018-01-02` to `2026-11-24` (`2,237` daily observations per ticker; `NKE` extends back to `2014-01-02` with `3,242` rows).
  - **Columns:** `Date`, `Adj Close`, `Close`, `High`, `Low`, `Open`, `Volume`.
  - **Benchmarks:** `_GSPC` (`2014-01-02` to `2026-11-20`, `3,242` rows), `_IXIC` (`3,242` rows), `_GDAXI` (`3,270` rows), `_NSEI` (`3,166` rows).
- **Corporate Actions (`data/raw/splits/`):** **37/37** `{TICKER}_splits.csv` files present. Dividend adjustments are embedded in `Adj Close` (verifiable via `check_dividend_yield_consistency()`).

### B. Point-in-Time Fundamental & Forensic Data (`data/processed/forensics/`)
- `raw_canonical_panel.csv`: **263** company-years across **37** tickers (`FY2019–FY2026`, `period_end` `2019-01-27` to `2026-09-27`, `filing_date` `2019-02-21` to `2026-11-04`, **0 null `filing_date`s**; 4 to 8 years per company, median 7.0).
- `forensic_panel.csv`: Point-in-time Beneish M-Score, Sloan accruals, Piotroski F-Score, Altman `Z`/`Z'`/`Z''`, and Financial Reality Checks aligned by `filing_date`.
- `sec_source_provenance.csv`: **7,598** XBRL tag provenance records across all 37 companies.

### C. Macro & Risk-Free Series (`data/raw/macro/`)
- **46** cached FRED files including `DGS10`, `DGS3MO`, `CPIAUCSL`, `CPILFESL`, `DCOILWTICO`, `DEXUSEU`, etc.

### D. NLP & Text Intelligence (`data/processed/text_intelligence/`)
- **12** companies, **93/93** parsed `10-K`/`10-Q` filings (`2023-01-27` to `2026-11-30`), `sentiment_company_timeline.csv`, `guidance_timeline.csv`, `risk_factor_changes.csv`, `claim_outcome_validation.csv`.

---

## 3. Critical Data Gaps & Explicit Limitations

| Gap / Limitation | Impact on Phase 9 | Mitigation / Honest Scope |
|---|---|---|
| **No delisted/bankrupt stocks (Survivorship Bias)** | All 37 tickers survived to 2026; raw backtests overstate realized live returns | Explicitly label results as *conditional on 2026 survivor universe*; add synthetic delisting/survivorship-haircut stress tests; do not claim survivorship-free alpha |
| **Small cross-section (`N = 37`)** | Insufficient breadth for 10-decile sorts or Fama-French factor construction | Restrict cross-sectional sorts to **terciles/quartiles** (9–12 stocks/leg); report wide confidence intervals & bootstrap p-values |
| **Annual-only 37-company fundamentals** | `raw_canonical_panel.csv` is annual `10-K` (`FY2019–FY2026`); no 37-company `10-Q` panel | Fundamental/forensic signals update **only after `10-K` `filing_date`**; no intra-year quarterly fundamental rebalancing unless quarterly data is ingested |
| **No historical bid-ask quotes or borrow fees** | Cannot observe exact historical slippage or short-borrow availability | Model transaction costs via explicit, configurable **bps cost tiers** (commission + estimated spread + market impact) and borrow-fee sensitivity sweeps |
| **Short NLP history (`2023–2026`, `12` names)** | Only ~3.8 years and 12 tickers for Phase 8 signals | Treat Phase 8 NLP signals as **exploratory / event-study only**; exclude from long-horizon walk-forward claims |
| **No intraday / exact-second timestamps** | `filing_date` is date-level (SEC `acceptanceDateTime` is only in `submissions` JSONs, not in `raw_canonical_panel.csv`) | Enforce conservative **`filing_date + 1 trading day` (`t + 1` open/close)** execution lag so same-day after-close filings never leak |

---

## 4. Proposed Phase 9 Architecture (Not Yet Created)

```
config/
  backtesting.yaml                     # Universes, benchmarks, cost tiers, execution lag, OOS splits

erp_core/backtesting/
  __init__.py
  common.py                            # Config loader, trading calendar, point-in-time date alignment
  efficiency.py                        # Weak-form efficiency: autocorrelation, Lo-MacKinlay VR, runs, ARCH/vol clustering, calendar
  factors.py                           # Point-in-time factor builder (Momentum, Low-Vol, Quality, Value, Investment, Profitability)
  signals.py                           # Modular signal registry (Phase 7 forensic, Phase 8 NLP, price/macro signals) + hypothesis specs
  portfolio.py                         # Long-only / long-short / equal / cap / rank weighting, constraints, turnover
  execution.py                         # t+1 execution lag, split/adj-close handling, parameterized commission/slippage/borrow costs
  backtester.py                        # Walk-forward / rolling portfolio simulation engine with look-ahead guards
  evaluation.py                        # CAGR, Vol, Sharpe, Sortino, MaxDD, Calmar, IR, Alpha/Beta, Win/Hit rate, t-stats, BH-FDR
  robustness.py                        # IS/OOS splits, parameter sensitivity, subperiod/sector checks, leakage detector

src/backtesting/
  __init__.py
  run_efficiency_analysis.py           # Runs weak-form market efficiency suite on 37 tickers + benchmarks
  run_factor_research.py               # Builds point-in-time factors & tercile/quartile tests
  run_signal_backtests.py              # Tests hypothesis-driven signals from Phases 3, 7, 8
  run_robustness_audit.py              # Walk-forward, cost sensitivity, multiple-testing FDR, survivorship stress tests
  build_backtesting_suite.py           # Master Phase 9 orchestrator -> data/processed/backtesting/
```
