# Phase 9 — Statistical & Backtesting Methodology

## 1. Market Efficiency Analysis (`erp_core/backtesting/efficiency.py`)
Tests applied to daily (`D`) and weekly (`W`) log/simple returns for each ticker (`2018–2026`) and benchmark (`_GSPC`, `_IXIC`):
- **Serial Dependence & Autocorrelation:** Ljung-Box Q-test (`lags = 1, 5, 10, 20`) and lag-1/lag-5 autocorrelation with Newey-West standard errors.
- **Random Walk Hypothesis:** Lo-MacKinlay Variance Ratio test (`q = 2, 5, 10, 20`) under heteroskedasticity-robust (`z*`) assumptions.
- **Runs Test:** Non-parametric Wald-Wolfowitz runs test on return signs.
- **Volatility Clustering:** Ljung-Box Q-test on squared returns $r_t^2$ and absolute returns $|r_t|$.
- **Momentum & Reversal:** Cross-sectional and time-series 12-1M momentum, 1M short-term reversal, and 1W reversal.
- **Calendar Anomalies:** Day-of-week and Turn-of-Month / January-effect ANOVA & regression with **Benjamini-Hochberg FDR** (`erp_core/macro.py`).

## 2. Point-in-Time Factor & Signal Construction (`factors.py`, `signals.py`)
Every factor/signal requires a pre-registered **economic hypothesis** before testing:
- **Price-Based (37 tickers, 2018–2026):**
  - *Momentum (`12-1M`):* Trailing 252-day return skipping most recent 21 trading days.
  - *Low Volatility:* Trailing 60-day / 252-day realized annualized volatility.
- **Fundamental & Forensic (37 tickers, `raw_canonical_panel.csv` + `forensic_panel.csv`, `2019–2026`):**
  - *Quality (`Piotroski F-Score`, `ROA`, `CFO/Assets`):* Available strictly on **`filing_date + 1 trading day`**.
  - *Earnings Quality / Accruals (`Sloan Accruals`, `Beneish M-Score`):* Available strictly on **`filing_date + 1 trading day`**.
  - *Value (`EBIT/EV` or `NI/MarketCap`):* Numerator from `filing_date`-lagged `10-K`; denominator (`MarketCap`) updated using point-in-time split-adjusted price (`Close * shares_ending_split_adj`) on rebalance date.
  - *Investment (`Asset Growth`):* YoY change in `total_assets` available after `filing_date + 1 trading day`.
  - *Size (`MarketCap`):* Excluded as a standalone cross-sectional factor because all 37 companies are large-cap US equities (insufficient small-cap dispersion), though retained for market-cap weighting.
- **NLP Signals (12 tickers, `2023–2026` — Exploratory Only):**
  - *MD&A Tone Delta (`lm_net_tone_delta`) & Guidance Revisions:* Tested via event-study CAR (`erp_core/event_study.py`) and short-horizon signal decay only.

## 3. Execution, Corporate Actions & Transaction Cost Model (`execution.py`, `portfolio.py`)
- **Signal-to-Execution Lag:** Signal computed at close of day $t$ (using only data with `available_date <= t`, where `available_date = filing_date + 1 trading day` for SEC filings). Order executes at **`t + 1` Open** (or **`t + 1` Close** as sensitivity). Never execute at day $t$'s close on day $t$'s signal.
- **Total Return vs Price Return:** Portfolio valuation uses `Adj Close` ratios (capturing dividends and splits), while share-count / price-level sanity checks cross-reference `data/raw/splits/`.
- **Transaction Costs (Explicitly Parameterized):**
  - Base case: `10 bps` one-way (`5 bps` commission/fees + `5 bps` estimated half-spread/slippage).
  - Stress cases: `0 bps` (gross), `25 bps`, `50 bps` one-way.
  - Shorting (when enabled): Additional annualized borrow-cost drag (e.g., `50–150 bps/yr` parameterized) and explicit short-leg turnover tracking.

## 4. Bias-Prevention & Multiple-Testing Framework (`robustness.py`)
- **Look-Ahead Guard:** Hard assertion that `signal_date >= filing_date + 1 trading day` and `execution_date > signal_date`. Synthetic leakage tests will inject future `filing_date` or `t+1` returns to verify the engine raises/rejects leakage.
- **In-Sample / Out-of-Sample & Walk-Forward:** Split `2019–2026` into explicit IS (`2019–2022`) and OOS (`2023–2026`) windows plus rolling walk-forward evaluation.
- **Multiple-Hypothesis Correction:** Apply `benjamini_hochberg()` across all tested signals, efficiency tests, and calendar anomalies, reporting both raw $p$-values and BH-adjusted $q$-values.
- **Survivorship Sensitivity:** Report baseline results explicitly as *conditional on 2026 survivor universe* and include a parametric delisting-haircut stress test.

## 5. Performance & Risk Metrics (`evaluation.py`)
CAGR, annualized volatility, Sharpe ratio (vs daily `DGS3MO` / `DGS10`), Sortino ratio, maximum drawdown, Calmar ratio, Information ratio, CAPM Beta & Alpha (with Newey-West $t$-stats), win rate, hit ratio, one-way turnover, average holding period, and sector exposure breakdown.
