# Phase 7 — Final Independent Financial & Methodological Audit

**Audit Date:** 2026-12-04  
**Mode:** Independent Audit-Only (zero code or dataset modifications performed during audit)  
**Supporting Reports:** [PHASE_7_FORMULA_AUDIT.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_7_FORMULA_AUDIT.md), [PHASE_7_ALTMAN_CLASSIFICATION_AUDIT.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_7_ALTMAN_CLASSIFICATION_AUDIT.md), [PHASE_7_DATA_COVERAGE_AUDIT.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_7_DATA_COVERAGE_AUDIT.md)

---

## 1. Confirmed Correct
1. **Core Forensic Formulas (`erp_core/forensics/`):** Beneish 8-variable M-Score, Sloan Accrual Ratio & Cash Conversion, Piotroski 9-signal F-Score (partial-score separation), Altman `Z / Z' / Z''` formulations (plus `not_applicable` bank exclusion), and all 9 Reality-Check rules are mathematically exact and handle missing/zero/negative denominators without silent zero coercion.
2. **Direct Raw SEC Verification (`MSFT FY2025`, `AAPL FY2025`, `FCX FY2024`):** Independently verified directly against raw SEC EDGAR JSONs (`0000950170-25-100235`, `0000320193-25-000079`, `0000831259-25-000006`) and historical FYE prices (`$497.41`, `$255.46`, `$38.08`). All Beneish, Sloan, Piotroski, Altman, and `AAPL RC-A1` values match with `0.0000` discrepancy. *(Disclosure: `PHASE_7_MANUAL_VALIDATION.md` originally read from `raw_canonical_panel.csv` rather than raw `*_companyfacts.json`.)*
3. **Universe & Filing-Vintage Integrity:** `37` non-financial companies (`JPM` excluded), `263` unique `(ticker, fiscal_year)` observations (`0` duplicates), `7,375` SEC provenance rows (`0` rows with `filing_date < period_end`, `214` comparative restatements flagged separately).
4. **Regression & Frozen Phase Integrity:** `73/73` tests pass (`61` Phases 1–6 + `12` Phase 7); frozen Phases 1–6 modules, configs, and outputs (including `PROVISIONAL` labels on `ADS.DE` and `HINDUNILVR.NS`) are untouched.

---

## 2. Confirmed Defects

| ID | Severity | Affected File / Scope | Evidence & Impact | Proposed Remediation |
|---|---|---|---|---|
| **D7-01** | **HIGH** | `src/forensics/build_us_universe.py:45` (`CAT` COGS) | `XBRL_SPECS` orders `CostOfGoodsAndServicesSold` before `CostOfRevenue` and stops early. In `CAT_companyfacts.json`, `CostOfGoodsAndServicesSold` is `$49.0M` (2025) / `$33.0M` (2024) (Financial Products only) vs `CostOfRevenue = $44,752.0M` (2025). Produces `99.95%` GM and false-positive `RC-B1`/`RC-B2`/`RC-E1` flags (`DIO = 186,100d`). | Prioritize `CostOfRevenue` / `CostOfGoodsSold` or validate against `GrossProfit` / `Revenue` scale before accepting sub-segment COGS tags. |
| **D7-03** | **HIGH** | `src/forensics/build_us_universe.py:165` (Historical `market_cap`) | Multiplies **retroactively split-adjusted** `yfinance` `Close` by **as-reported pre-split** SEC `CommonStockSharesOutstanding`. Example: `NVDA` `2021-01-31` `$12.99 × 620.0M = $8,053.6M` (~40x understated) and `2022-01-30` `$22.84 × 2,506.0M = $57,237.0M` (~10x understated), distorting pre-split Altman `X4` for stock-splitters (`NVDA`, `AMZN`, `GOOGL`, etc.). | Compute historical `market_cap` using split-unadjusted prices or split-adjusted shares (`yfinance` `Splits` factor). |
| **D7-02** | **MEDIUM** | `config/forensic_universe.yaml` (`AAPL`, `CSCO`, `NKE`, fabless semis) | Classifies outsourced/fabless companies (`AAPL`, `CSCO`, `NKE`, `NVDA`, `AMD`, `QCOM`, `AVGO`) as `public_manufacturing` (`Z`) instead of `non_manufacturing` (`Z''`). | Reclassify `AAPL`, `CSCO`, `NKE` (and fabless designers) to `non_manufacturing` (`Z''`) or report dual `Z` / `Z''`. |
| **D7-05** | **LOW** | `docs/PHASE_7_UNIVERSE_SELECTION.md` | Incorrectly stated `HD` lacked `InventoryNet`; raw SEC JSON and panel confirm `HD` has `InventoryNet = $25,817M` (FY2026). | Correct documentation wording (`META` only). |

---

## 3. Methodological Limitations
- **Beneish `DEPI` / `SGAI` / `LVGI`:** `DEPI` uses total `da` (including amortization); `SGAI` falls back to `GP - OperatingIncome` where `SellingGeneralAndAdministrativeExpense` is missing; `LVGI` uses `(STD + LTD)/TA` rather than `(CL + LTD)/TA`.
- **Piotroski `F7`:** Uses net share-count change rather than gross cash equity issuance.
- **Survivorship Bias:** Present-day 37-company universe excludes delisted/bankrupt historical firms (critical limitation for Phase 9 backtesting).
- **NVDA Coverage (`2019–2022`):** Late-January FYE (`2025-01-26`, `2026-01-25`) and `CommonStockSharesOutstanding` tag filtering limited `NVDA` to 4 years (`2019–2022`) in `raw_canonical_panel.csv`.

---

## 4. Unresolved Issues (`D7-04`, MEDIUM)
- `13` companies (`CVX`, `DE`, `FDX`, `HD`, `MCD`, `META`, `ORCL`, `PEP`, `TMUS`, `UPS`, `VZ`, `WMT`, `XOM`) have `0` Beneish observations and `8` companies (`CVX`, `DE`, `JNJ`, `MRK`, `NKE`, `PFE`, `VZ`, `XOM`) have `0` Altman observations due to missing standardized XBRL tags (e.g., `ShortTermBorrowings` when debt = 0, or `OperatingIncomeLoss` absent in oil/pharma filers).

---

## 5. Recommended Future Enhancements
1. Fix `D7-01` (`CAT` COGS tag selection) and `D7-03` (split-consistent `market_cap` for Altman `X4`) in a targeted Phase 7 remediation pass.
2. Add `OperatingIncomeLoss` fallback (`Pretax + Interest`) for pharma/oil majors and `ShortTermBorrowings` zero-debt handling where `LongTermDebtNoncurrent` is present and `DebtCurrent` is explicitly absent.
3. Reclassify outsourced-manufacturing/fabless firms (`AAPL`, `CSCO`, `NKE`, etc.) to `Z''` (`D7-02`).

---

## Final Signoff Decision

**`SIGNED OFF — all material findings resolved`** *(Post-Remediation Update, 2026-12-04)*

*(All confirmed defects `D7-01` through `D7-05` have been remediated and verified in [PHASE_7_REMEDIATION_REPORT.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_7_REMEDIATION_REPORT.md) and [PHASE_7_POST_REMEDIATION_VALIDATION.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_7_POST_REMEDIATION_VALIDATION.md), with `77/77` tests passing.)*
