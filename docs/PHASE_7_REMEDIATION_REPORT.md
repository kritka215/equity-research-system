# Phase 7 — Targeted Remediation Report

**Date:** 2026-12-04  
**Pre-Remediation Snapshot Preserved At:** `data/processed/forensics/pre_remediation_snapshot/`  
**Regression Result:** **77/77 passing** (`pytest tests/ -v`, `7.22s`, 0 failed, 0 skipped)

---

## Summary of Remediated Findings

| Finding ID | Original Severity | Root Cause | Files Changed | Method of Correction |
|---|---|---|---|---|
| **D7-01** | **HIGH** | `XBRL_SPECS` ordered `CostOfGoodsAndServicesSold` ahead of `CostOfRevenue`, selecting `CAT` Financial Products COGS (`$33M–$160M`) instead of consolidated COGS (`$40,199M–$44,752M`). | `src/forensics/build_us_universe.py:32` | Reordered `cost_of_revenue` tag priority to `["CostOfRevenue", "CostOfGoodsSold", "CostOfGoodsAndServicesSold", "CostOfServices"]`. |
| **D7-02** | **MEDIUM** | Outsourced-assembly / fabless / brand-marketing companies (`AAPL`, `CSCO`, `NKE`, `NVDA`, `AMD`, `QCOM`, `AVGO`) were classified as `public_manufacturing` (`Z`). | `config/forensic_universe.yaml` | Reclassified to `non_manufacturing` (`Z''`) with explicit `altman_rationale` per company; retained `Z` for integrated manufacturers (`INTC`, `TSLA`, `CAT`, `HON`, `DE`, `KO`, `PEP`, `PG`, `JNJ`, `MRK`, `PFE`, `ABT`, `XOM`, `CVX`, `FCX`). |
| **D7-03** | **HIGH** | Split-adjusted `yfinance` `Close` was multiplied by as-reported pre-split SEC `CommonStockSharesOutstanding`, understating pre-split `market_cap` (`NVDA` 40x in 2021, `AMZN` 20x in 2019–2021). | `src/forensics/build_us_universe.py:167-205` | Cached stock splits (`data/raw/splits/{ticker}_splits.csv`), computed `cum_split_factor` after `period_end`, unadjusted `Close` (`fye_share_price = fye_share_price_split_adj * cum_split_factor`), and multiplied by PIT shares. |
| **D7-04** | **MEDIUM** | Missing `AccountsNotesAndLoansReceivableNetCurrent` (`PEP`), `DepreciationAmortizationAndAccretionNet` (`WMT`), and `OperatingIncomeLoss` (`NKE`, `JNJ`, `MRK`, `PFE`, `CVX`, `XOM`). | `src/forensics/build_us_universe.py:47,54,195` | Mapped verified equivalent XBRL tags (`PEP`, `WMT`) and derived `operating_income = GrossProfit - SGA` or `Pretax + InterestExpense`; preserved genuinely missing tags (`DE`, `VZ`) as `NaN`. |
| **D7-05** | **LOW** | `PHASE_7_UNIVERSE_SELECTION.md` grouped `HD` with `META` as lacking `InventoryNet`. | `docs/PHASE_7_UNIVERSE_SELECTION.md` | Corrected documentation (`HD` carries `InventoryNet = $25,817M` in FY2026; only `META` lacks `InventoryNet`). |

---

## Detailed Before / After Comparisons

### 1. `D7-01`: Caterpillar (`CAT`) Consolidated COGS & Reality Checks
- **COGS & Gross Margin:**
  - **2023:** `$160.0M` (`99.76%` GM) → **`$42,767.0M`** (`36.23%` GM)
  - **2024:** `$33.0M` (`99.95%` GM) → **`$40,199.0M`** (`37.97%` GM)
  - **2025:** `$49.0M` (`99.93%` GM) → **`$44,752.0M`** (`33.79%` GM)
- **Downstream Impact (FY2024):**
  - Beneish `GMI`: `0.9981` → `0.9540` (`M-Score`: `-2.5748` → `-2.5981`).
  - False-positive FY2024 reality checks (`RC-B1: 0.8096`, `RC-B2: +148,327.9d`, `RC-E1: +81,474.9d`) eliminated (`0` flags in FY2024); `CAT` valid Beneish years increased `3 → 6`.

### 2. `D7-03`: Split-Consistent Historical Market Capitalization
| Ticker | FY | Old Split-Adj Price | Cum. Split Factor | New Unadjusted Price | Old Market Cap ($M) | New Market Cap ($M) |
|---|---:|---:|---:|---:|---:|---:|
| `NVDA` | 2021 | $12.99 | 40.0x | **$519.59** | $8,053.6 | **$322,145.8** |
| `NVDA` | 2022 | $22.84 | 10.0x | **$228.40** | $57,237.0 | **$572,370.4** |
| `AMZN` | 2021 | $166.72 | 20.0x | **$3,334.34** | $84,859.0 | **$1,697,179.0** |
| `AAPL` | 2019 | $54.71 | 4.0x | **$218.82** | $243,067.2 | **$972,268.9** |
| `TSLA` | 2021 | $352.26 | 3.0x | **$1,056.78** | $363,884.6 | **$1,091,653.8** |

### 3. `D7-02`: Altman Formulation Reclassifications (Latest FY)
- `AAPL`: `Z (12.7009)` → **`Z'' (3.2024, safe)`**
- `CSCO`: `Z (4.2766)` → **`Z'' (1.3566, grey)`**
- `NKE`: `Z (nan)` → **`Z'' (3.3731, safe)`**
- `NVDA`: `Z (4.4926)` → **`Z'' (7.9511, safe)`**
- `AMD`: `Z (16.1008)` → **`Z'' (6.8479, safe)`**

### 4. `D7-04`: Coverage Improvements & Remaining Limitations
- **Newly Resolved Coverage:** `PEP` Beneish `0→6`, `WMT` Beneish `0→7`, `CAT` Beneish `3→6`; `NKE` Altman `0→8`, `CVX` `0→7`, `JNJ` `0→7`, `MRK` `0→7`, `XOM` `0→7`, `PFE` `0→5`, `HON` `4→7`.
- **Remaining Zero-Altman (`2`):** `DE` (unclassified BS without `AssetsCurrent`/`LiabilitiesCurrent`), `VZ` (missing `Liabilities` & `StockholdersEquity` in standard tags).
- **Remaining Zero-Beneish (`11`):** `CVX`, `DE`, `FDX`, `HD`, `MCD`, `META`, `ORCL`, `TMUS`, `UPS`, `VZ`, `XOM` (genuinely missing `ShortTermBorrowings` / `GrossProfit` / `PPE` / `Receivables` in standardized CompanyFacts).
