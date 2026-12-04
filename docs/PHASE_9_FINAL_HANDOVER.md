# Phase 9 — Final Handover

## 1. Architecture & Modules
- **Config:** `config/backtesting.yaml`
- **Core (`erp_core/backtesting/`):** `common.py`, `calendar.py`, `point_in_time.py`, `returns.py`, `efficiency.py`, `factors.py`, `signals.py`, `portfolio.py`, `execution.py`, `backtester.py`, `evaluation.py`, `robustness.py`, `reporting.py`
- **Pipelines (`src/backtesting/`):** `run_efficiency_analysis.py`, `run_factor_research.py`, `run_signal_backtests.py`, `run_robustness_audit.py`, `build_backtesting_suite.py`

## 2. Reproduction Commands
```powershell
.\.venv\Scripts\python.exe -m src.backtesting.build_backtesting_suite
.\.venv\Scripts\python.exe -m pytest tests/ -q
```

## 3. Outputs (`data/processed/backtesting/`)
`price_panel.csv`, `return_panel.csv`, `benchmark_returns.csv`, `point_in_time_panel.csv`, `efficiency_tests.csv`, `factor_scores.csv`, `factor_portfolio_returns.csv`, `factor_summary.csv`, `signal_panel.csv`, `signal_validation.csv`, `portfolio_returns.csv`, `portfolio_holdings.csv`, `trade_log.csv`, `turnover.csv`, `transaction_costs.csv`, `performance_metrics.csv`, `robustness_results.csv`, `strategy_comparison.csv`, `research_summary.json`.

## 4. Known Accepted Limitations
- Conditional on 2026 surviving 37-company Phase 7 universe (no delisted firms; survivorship bias cannot be eliminated with current data).
- Small cross-section (`N = 37`; tercile sorting only).
- Annual `10-K` fundamental frequency (`filing_date + 1 trading day` conservative availability; exact intraday SEC acceptance timestamps not in `raw_canonical_panel.csv`).
- Estimated `10 bps` one-way transaction cost (`0/10/25/50 bps` sensitivity) and hypothetical `100 bps/yr` short-borrow fee.
- Phase 8 NLP signals exploratory (`12` companies, `2023–2026`, `FinBERT` unavailable, `100` human labels pending).
