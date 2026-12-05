# NIKE (NKE) — PHASE 3 MARKET INTELLIGENCE REPORT

**As-Of Date:** 2026-11-20 (Last complete NYSE trading day; partial intraday bar on 2026-11-23 excluded)  
**Reference Close Price:** $32.92 (exact match to Phase 1 `$32.92`)  
**Sample Period:** 2014-01-01 to 2026-11-20 (3,242 trading days; ~12.9 years)  

---

## Epistemic Classification Notice
Throughout this report, statements are explicitly separated into:
- **FACT:** Directly observed prices, SEC filing timestamps, and exact historical counts.
- **ESTIMATE:** Econometric parameters (beta, CARs, volatility, Sharpe/Sortino, DCF values) subject to estimation error.
- **ASSUMPTION:** Methodological choices (5Y weekly window, Blume shrinkage, `[-250,-30]` estimation window).
- **JUDGMENT:** Analytical synthesis and investment implications.

---

## 1. Data Integrity, Reconciliation & Caveats

- **Price Reconciliation (FACT):** Cached `NKE` unadjusted `Close` on `2026-11-20` is **$32.92**, reconciling to the cent with Phase 1 (`$32.92`).
- **Dividend Yield Check (FACT):** Over 2014–2026, NKE `Adj Close` annualized total return is **0.03%** vs unadjusted `Close` price return of **-1.33%** — a spread of **1.36%/yr**, consistent with Nike's historical ~1.5%–2.0% dividend yield.
- **Data Limitations (ASSUMPTION / CAVEAT):**
  - *yfinance is unofficial:* Used for equity/ETF OHLCV; cross-checked against Phase 1 reference price.
  - *Survivorship bias:* Peers (`LULU`, `DECK`, `COLM`, `UAA`, `VFC`) were selected today and survived through 2026; delisted/acquired athletic-apparel peers are absent.
  - *UAA share classes:* Under Armour created non-voting Class C (`UA`) shares in 2016 while Class A (`UAA`) retains historical continuity back to 2014 in Yahoo Finance.
  - *XLY concentration:* `XLY` (Consumer Discretionary SPDR) is heavily concentrated in `AMZN` and `TSLA`; `XRT` (SPDR S&P Retail ETF, equal-weighted) is included as a less concentrated secondary retail benchmark.

---

## 2. Historical Market Performance (Workstream A)

| Security | Full Ann. Return (2014–2026) | Full Ann. Vol | 5Y Ann. Return (2021–2026) | Max Drawdown (Full) |
|---|---:|---:|---:|---:|
| **NKE** | **0.03%** | **30.76%** | **-20.69%** | **-79.67%** |
| **^GSPC (S&P 500)** | **10.87%** | **17.28%** | **10.95%** | **-33.92%** |
| **Peer Basket (EW)** | **5.22%** | **30.88%** | **-7.00%** | **-56.99%** |

**JUDGMENT:** Nike's long-term 2014–2026 total return was severely depressed by the multi-year post-2021 drawdown, turning a strong 2014–2021 compounder into a lagging 5-year performer relative to both the S&P 500 and the equal-weight peer basket (driven by `DECK` and `LULU` outperformance, partially offset by `UAA` and `VFC` weakness).

---

## 3. Risk, Volatility & Beta Reconciliation (Workstream B)

### Phase 1 Beta Exact Reconciliation (FACT / ESTIMATE)
- **Phase 1 Specification:** 5-year weekly (`W-FRI`) OLS vs `^GSPC` (`2021-01-01` to `2026-11-20`, `n = 260` weeks).
- **Reproduced Raw OLS Beta:** **1.0195** (SE = `0.1139`, 95% CI: `[0.7963, 1.2427]`, R² = `0.237`).
- **Reproduced Blume Beta:** **1.0131** — **Exact match to Phase 1 (`1.0131`)**.

### Sharpe: Time-Varying FRED `DTB3` vs Constant `5.04%` Risk-Free Rate

| Window | Sharpe (Time-Varying `DTB3`) | Sharpe (Constant `5.04%` Rf) | Sortino (`DTB3` MAR) | Downside Dev |
|---|---:|---:|---:|---:|
| Full (2014–2026) | 0.093 | -0.004 | 0.132 | 21.68% |
| 5Y (2021–2026) | -0.577 | -0.625 | -0.783 | 25.80% |

*Return & Annualization Conventions (ASSUMPTION):*
- `ann_return` uses geometric (compound) trading-day annualization `(1 + R_cum)^(252 / n_obs) - 1` (`check_dividend_yield_consistency` uses `365.25` calendar days for yield comparison; difference `< 0.0001%`).
- **Sharpe** and **Sortino** use *arithmetic* annualized excess return `mean(r - rf) * 252` in the numerator (`+2.86%` pre-Rf over 2014–2026), whereas **Treynor** uses *geometric* compound excess return `(ann_return - mean_ann_rf) / beta` (`+0.03% - 1.93% = -1.90%`). Because NKE's `30.76%` volatility creates `~4.7%` variance drag, arithmetic excess return is slightly positive while geometric excess return is negative, producing opposite signs (`+0.093` Sharpe / `+0.132` Sortino vs `-0.0185` Treynor).
- Using today's `5.04%` risk-free rate across 2014–2021 (when 3M T-bills yielded near 0%) understates historical Sharpe; time-varying `DTB3` accurately reflects prevailing opportunity cost.

### Beta 95% CI → WACC → Phase 1 DCF Valuation Sensitivity

| case | beta_raw | beta_blume | cost_of_equity | wacc | enterprise_value_usd_m | equity_value_usd_m | implied_value_per_share |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 95% CI Low | 0.7963 | 0.8635 | 0.0885 | 0.0822 | 70941.5000 | 72026.5000 | 48.6300 |
| Point Estimate (Phase 1) | 1.0195 | 1.0131 | 0.0951 | 0.0879 | 64453.9000 | 65538.9000 | 44.2500 |
| 95% CI High | 1.2427 | 1.1626 | 0.1017 | 0.0936 | 59046.4000 | 60131.4000 | 40.6000 |

---

## 4. Benchmark & Peer Relationships (Workstream E)

| benchmark | active_return_ann | tracking_error_ann | information_ratio | upside_capture | downside_capture | up_market_beta | down_market_beta |
| --- | --- | --- | --- | --- | --- | --- | --- |
| ^GSPC | -0.1084 | 0.2538 | -0.4274 | 0.9530 | 1.0297 | 1.0409 | 0.9967 |
| Peer_Basket | -0.0519 | 0.2560 | -0.2026 | 0.6344 | 0.6430 | 0.6766 | 0.6587 |
| XLY | -0.1113 | 0.2440 | -0.4560 | 0.8674 | 0.9254 | 0.9360 | 0.8754 |
| XRT | -0.0689 | 0.2732 | -0.2521 | 0.6446 | 0.6560 | 0.6276 | 0.6899 |

**JUDGMENT:** NKE exhibits unfavorable asymmetry over 2014–2026 (downside capture exceeds upside capture relative to S&P 500), reflecting idiosyncratic brand/China/inventory shocks occurring even during broader equity bull markets (2023–2026).

---

## 5. Macroeconomic Intelligence & Transmission Mechanisms (Workstream C)

- **Sample & Methodology (ASSUMPTION):** Stationary monthly changes (`diff` for rates/spreads/sentiment, `pct_change` for CPI/PCE/Retail/FX/commodities) across pre-specified lags `{0, 1, 3}` months. FRED series reflect current revised vintages (not real-time ALFRED).
- **Multiple-Testing Correction (Benjamini-Hochberg FDR across `m = 45` hypotheses):**
  - Unadjusted `p < 0.05` flags 8 indicator-lag pairs, but **only 3 survive 5% BH FDR** across the full 45-test family: `DTWEXBGS` (lag 0, `r = -0.324`, raw `p = 0.000045`, **`q = 0.0012`**), `DEXCHUS` (lag 0, `r = -0.321`, raw `p = 0.000053`, **`q = 0.0012`**), and `CPIAUCSL` (lag 3, `r = -0.262`, raw `p = 0.00112`, **`q = 0.0168`**).
  - `DGS10` (lag 0, `p = 0.0094`, **`q = 0.1057`**), `RSCCAS` (lag 3, `q = 0.157`), `DGS2` (lag 0, `q = 0.177`), and `PCOTTINDUSDM` (lag 1, `q = 0.243`) do **not** survive 5% FDR across the full family.
- **Documented Data Gaps:** Ocean freight spot indices (Drewry WCI / Freightos), Conference Board Consumer Confidence, and real-time China retail apparel series are not freely available on FRED; `DCOILWTICO` (energy/logistics proxy), `UMCSENT` (Univ. of Michigan Sentiment), and `DEXCHUS` (CNY/USD) are used as documented proxies.
- **Nike Transmission Mechanisms (JUDGMENT):**
  1. *Interest Rates (`DGS10`, `FEDFUNDS`):* Higher discount rates compress long-duration growth multiples and raise WACC, while tightening US consumer discretionary budgets.
  2. *USD Exchange Rate (`DTWEXBGS`, `DEXCHUS`):* A stronger USD creates direct revenue translation headwinds (~58% international revenue) and gross-margin pressure via USD-denominated sourcing vs local-currency sales.
  3. *Inflation (`CPIAUCSL`, `CPILFESL`):* Erodes discretionary purchasing power for mid-tier footwear and compresses SG&A/wage leverage.
  4. *Consumer Spending (`RSAFS`, `RSCCAS`, `PCE`, `UMCSENT`):* Clothing & accessories retail sales (`RSCCAS`) track domestic wholesale sell-through demand.
  5. *Commodities & Tariffs (`DCOILWTICO`, `PCOTTINDUSDM`):* Crude oil drives ocean/air freight costs; cotton affects apparel COGS with a 2–3 quarter inventory lag.
- **Caution:** Correlations — even those surviving BH FDR — measure linear historical association and are **NOT evidence of causation**. `DTWEXBGS` and `DEXCHUS` are collinear expressions of broad USD strength.

---

## 6. Event Study Findings (Workstream D)

- **Methodology (ASSUMPTION):** Market model estimated over `[-250, -30]` trading days (excluding other events' `[-5, +5]` windows, requiring `>= 100` obs). Earnings dates derived deterministically from SEC EDGAR 8-K Item 2.02 `acceptanceDateTime` converted to `US/Eastern` (`>= 16:00 ET` mapped to next trading day).
- **Sample-Size Limit (FACT / JUDGMENT):** Nike-only earnings sample (`n = 44`) is **too small for strong statistical inference**; therefore, we also report a **pooled peer panel** (`n = 213`) and market-adjusted (`R_i - R_m`) robustness statistics.
- **No Consensus Data (FACT):** Because historical sell-side EPS consensus estimates are not available without a commercial feed, earnings surprises are measured using a **strictly prior-data seasonal random-walk SUE** (`SUE_t = (EPS_t - EPS_{t-4}) / std(prior_diffs)`), supplemented by a hand-coded guidance-change table in `config/NKE.yaml`.
- **Non-Earnings Events:** CEO transition (8-K `2024-09-19` after close -> Day 0 `2024-09-20`), tariff announcements (`2025-02-03`, `2025-04-03`, `2025-04-09`), and product events are reported descriptively with **no significance claims** due to severe market-wide confounding.

---

## 7. Market-Implied vs Fundamental Synthesis (Integration)

| metric | value | unit | type | interpretation |
| --- | --- | --- | --- | --- |
| Market Price (as_of 2026-11-20) | 32.9200 | USD/share | FACT | NYSE closing price on as_of date; matches Phase 1 |
| Phase 1 Bear DCF Value | 16.5000 | USD/share | ESTIMATE | -49.9% vs market; adverse 9.50% WACC, 1.5% g |
| Phase 1 Base DCF Value | 44.3300 | USD/share | ESTIMATE | +34.7% vs market; 8.79% WACC, 2.5% g, Win Now recovery |
| Phase 1 Bull DCF Value | 69.3200 | USD/share | ESTIMATE | +110.6% vs market; 8.50% WACC, 3.0% g |
| Reverse-DCF Implied Terminal Growth (g*) | -0.3800 | % | ESTIMATE | Market prices perpetual nominal contraction (-1.18%/yr) at 8.79% WACC |
| Realized Annualized Volatility (2014-2026) | 30.7600 | % | FACT | Elevated equity volatility reflects earnings reset & tariff uncertainty |
| Realized Maximum Drawdown (2014-2026) | -79.6700 | % | FACT | Severe multi-year drawdown from Nov 2021 peak still unrecovered |

**JUDGMENT:** At `$32.92`, the market prices NKE for perpetual nominal decline (`g* = -0.38%`) and remains anchored near the Phase 1 Bear/Normalized-Comps floor (`$17.01`–`$28.34`), while the Phase 1/2 Base Case (`$45.72`) implies **+38.9% upside** if CEO Elliott Hill's "Win Now" turnaround restores operating margins toward 13% by FY2031. However, Nike's realized volatility (`30.8%`) and multi-year drawdown (`-79.7%`) underscore substantial execution and tariff risk.

---

## 8. Generated Outputs (`data/processed/nke/market_intelligence/`)

- **Data & Analytics (20 CSVs):** `market_prices.csv`, `market_returns.csv`, `performance_summary.csv`, `rolling_returns.csv`, `calendar_year_returns.csv`, `risk_metrics.csv`, `dividend_yield_check.csv`, `rolling_beta.csv`, `beta_wacc_dcf_sensitivity.csv`, `drawdown_analysis.csv`, `peer_comparison.csv`, `correlation_matrix.csv`, `macroeconomic_data.csv`, `macro_sensitivity.csv`, `event_calendar.csv`, `event_reconciliation_56.csv`, `event_study_results.csv`, `event_study_summary.csv`, `market_implied_vs_fundamental.csv`, `market_source_register.csv`.
- **Charts (8 PNGs):** 01_cumulative_returns.png, 02_rolling_volatility.png, 03_rolling_beta.png, 04_drawdown_chart.png, 05_peer_performance_comparison.png, 06_correlation_heatmap.png, 07_macro_sensitivity.png, 08_event_study_cars.png.
