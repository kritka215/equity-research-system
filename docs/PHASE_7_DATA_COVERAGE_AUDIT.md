# Phase 7 — Universe, Coverage, SEC XBRL & Point-in-Time Audit

**Audit Date:** 2026-12-04  
**Reconciled Totals:** `37` companies | `263` company-years (`0` duplicate `(ticker, fiscal_year)` pairs) | `FY2019–FY2026` | `7,375` SEC provenance rows (`214` with `restated_flag=True`).

---

## 1. Point-in-Time & Survivorship Findings
1. **Filing Vintage Integrity (`PASS`):** `0` provenance rows have `filing_date < period_end`. All `263` observations use the earliest `10-K` filing (`min(filed)`), while `214` comparative restatements are tracked separately in `latest_restated_value` / `restated_flag`.
2. **Historical Market Cap Split-Adjustment Bug (`D7-03`, HIGH/MEDIUM):** `build_us_universe.py:165` multiplies **retroactively split-adjusted** `yfinance` `Close` by **as-reported pre-split** SEC `CommonStockSharesOutstanding`. Example (`NVDA`): `2021-01-31` `fye_share_price = $12.99` (post-4:1 and post-10:1 splits) × `620.0M` pre-split shares = `$8,053.6M` (~40x understated); `2022-01-30` `$22.84 × 2,506.0M = $57,237.0M` (~10x understated). **Remediation:** Ingest split-unadjusted historical prices or apply split-adjusted diluted/ending shares.
3. **Survivorship Bias (`Accepted Limitation`):** Universe consists of 37 large/mid-cap firms surviving to `2026-12-04`; delisted/bankrupt firms are absent. Must be addressed before Phase 9 backtesting.

---

## 2. SEC XBRL Tag Audit (`CAT`, `CVX`, `DE`, `HD`, `META`)
- **`CAT` COGS Defect (`D7-01`, HIGH):** `CAT_companyfacts.json` has `CostOfGoodsAndServicesSold = $49.0M` (Financial Products only) vs `CostOfRevenue = $44,752.0M` (FY2025). `build_us_universe.py:45` picked `CostOfGoodsAndServicesSold` first, causing `99.95%` GM and false-positive `RC-B1`/`RC-B2`/`RC-E1` flags (`DIO = 186,100d`).
- **`CVX` & `DE` (`Verified Missing Inputs`):**
  - `CVX` **does** have `RetainedEarningsAccumulatedDeficit` (`$205,365M`) and `StockholdersEquity` (`$186,450M`), but lacks `OperatingIncomeLoss` -> `0` Altman obs (`requires_review_excluded_rd_or_upstream_opex`, preserved as `NaN`).
  - `DE` **does** have `RetainedEarningsAccumulatedDeficit` (`$59,676M`) and `StockholdersEquity` (`$25,950M`), but uses an unclassified balance sheet (no `AssetsCurrent`/`LiabilitiesCurrent`) -> `0` Altman/Piotroski `F6` obs (`missing_input`).
  - Post-correction (`2026-12-04`): `200` valid Altman observations across `30` companies (`7` zero-Altman companies: `CVX`, `DE`, `JNJ`, `MRK`, `PFE`, `VZ`, `XOM` preserved as missing/requires_review).
- **`HD` vs `META` Inventory (`D7-05`, LOW):** `HD` **does** have `InventoryNet` (`$25,817M` in FY2026; earlier `PHASE_7_UNIVERSE_SELECTION.md` inaccurately grouped `HD` with `META`). `META` genuinely has `0` inventory tags.

---

## 3. Full 37-Company Coverage Matrix (`universe_coverage_summary.csv`)

| Ticker | Sector | FY Range | Obs | Beneish | Sloan | Piotroski (9/9) | Altman | RC Flags |
|---|---|---|---:|---:|---:|---:|---:|---:|
| `AAPL` | Technology & Software | 2019–2026 | 8 | 7 | 7 | 7 | 8 | 10 |
| `ABT` | Healthcare | 2019–2025 | 7 | 6 | 6 | 6 | 7 | 9 |
| `ADBE` | Technology & Software | 2019–2025 | 7 | 6 | 6 | 6 | 7 | 10 |
| `AMD` | Semiconductors | 2019–2025 | 7 | 5 | 6 | 6 | 7 | 26 |
| `AMZN` | Consumer Disc. & Retail | 2019–2025 | 7 | 1 | 6 | 6 | 7 | 11 |
| `AVGO` | Semiconductors | 2019–2025 | 7 | 2 | 6 | 2 | 7 | 26 |
| `CAT` | Industrials | 2019–2025 | 7 | 3 | 6 | 3 | 7 | 9 |
| `COST` | Consumer Disc. & Retail | 2019–2026 | 8 | 7 | 7 | 7 | 8 | 2 |
| `CRM` | Technology & Software | 2019–2026 | 8 | 2 | 7 | 7 | 8 | 22 |
| `CSCO` | Technology & Software | 2019–2026 | 8 | 7 | 7 | 7 | 8 | 19 |
| `CVX` | Energy & Materials | 2019–2025 | 7 | 0 | 6 | 2 | 0 | 8 |
| `DE` | Industrials | 2019–2025 | 7 | 0 | 6 | 0 | 0 | 3 |
| `FCX` | Energy & Materials | 2019–2025 | 7 | 6 | 6 | 6 | 7 | 6 |
| `FDX` | Industrials | 2019–2026 | 8 | 0 | 7 | 0 | 8 | 4 |
| `GOOGL` | Technology & Software | 2019–2024 | 6 | 1 | 5 | 1 | 6 | 10 |
| `HD` | Consumer Disc. & Retail | 2019–2026 | 8 | 0 | 7 | 6 | 8 | 9 |
| `HON` | Industrials | 2019–2025 | 7 | 3 | 6 | 6 | 4 | 5 |
| `INTC` | Semiconductors | 2019–2025 | 7 | 3 | 6 | 6 | 7 | 18 |
| `JNJ` | Healthcare | 2019–2025 | 7 | 5 | 6 | 6 | 0 | 4 |
| `KO` | Consumer Staples | 2019–2025 | 7 | 4 | 6 | 4 | 7 | 3 |
| `MCD` | Consumer Disc. & Retail | 2019–2025 | 7 | 0 | 6 | 0 | 7 | 1 |
| `META` | Technology & Software | 2019–2025 | 7 | 0 | 6 | 4 | 7 | 12 |
| `MRK` | Healthcare | 2019–2025 | 7 | 6 | 6 | 6 | 0 | 10 |
| `MSFT` | Technology & Software | 2019–2026 | 8 | 7 | 7 | 7 | 8 | 0 |
| `NKE` | Consumer Disc. & Retail | 2019–2026 | 8 | 4 | 7 | 7 | 0 | 9 |
| `NVDA` | Semiconductors | 2019–2022 | 4 | 3 | 3 | 3 | 4 | 6 |
| `ORCL` | Technology & Software | 2019–2026 | 8 | 0 | 7 | 6 | 8 | 21 |
| `PEP` | Consumer Staples | 2019–2025 | 7 | 0 | 6 | 0 | 7 | 5 |
| `PFE` | Healthcare | 2019–2025 | 7 | 5 | 6 | 6 | 0 | 25 |
| `PG` | Consumer Staples | 2019–2026 | 8 | 6 | 7 | 7 | 8 | 4 |
| `QCOM` | Semiconductors | 2019–2026 | 8 | 5 | 7 | 7 | 8 | 10 |
| `TMUS` | Telecommunications | 2019–2025 | 7 | 0 | 6 | 0 | 7 | 10 |
| `TSLA` | Consumer Disc. & Retail | 2019–2025 | 7 | 6 | 6 | 6 | 7 | 10 |
| `UPS` | Industrials | 2019–2025 | 7 | 0 | 6 | 0 | 7 | 5 |
| `VZ` | Telecommunications | 2019–2025 | 7 | 0 | 6 | 0 | 0 | 5 |
| `WMT` | Consumer Disc. & Retail | 2019–2026 | 8 | 0 | 7 | 6 | 8 | 3 |
| `XOM` | Energy & Materials | 2019–2025 | 7 | 0 | 6 | 0 | 0 | 1 |
