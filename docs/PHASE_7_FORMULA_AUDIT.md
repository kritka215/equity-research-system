# Phase 7 — Independent Formula Audit

**Audit Date:** 2026-12-04  
**Mode:** Audit-Only (zero code modifications)

---

## 1. Beneish M-Score (`erp_core/forensics/beneish.py`)
- **Implemented Equation:**
  `M = -4.84 + 0.920*DSRI + 0.528*GMI + 0.404*AQI + 0.892*SGI + 0.115*DEPI - 0.172*SGAI + 4.679*TATA - 0.327*LVGI`
- **Comparison vs Beneish (1999) Accepted Methodology:**
  - `DSRI`, `GMI`, `AQI`, `SGI`: Exact match to Beneish (1999).
  - `DEPI`: Uses `da` (total D&A) in `Dep / (PPE + Dep)`. *Limitation (LOW):* For acquisition-heavy firms with material intangible amortization, bundling amortization into `da` slightly shifts `DEPI` vs pure PP&E depreciation.
  - `SGAI`: Uses `sga`. *Limitation (MEDIUM):* When `SellingGeneralAndAdministrativeExpense` is absent in SEC CompanyFacts, `build_us_universe.py` falls back to `GP - OperatingIncome`, which mixes R&D into SG&A for some tech firms.
  - `TATA`: `(NI_continuing - CFO) / Total_Assets_t`. Matches modern cash-flow-based Beneish formulation and avoids discontinued-operations distortion.
  - `LVGI`: `(STD + LTD) / TA`. *Nuance (LOW):* Beneish (1999) originally used `(Current_Liabilities + LTD) / TA`; using interest-bearing debt `(STD + LTD)` is economically cleaner, though missing `STD` tags cause `13` zero-Beneish firms (`D7-04`).
- **Checks:** Requires `fy_curr - fy_prev == 1`; never coerces missing values to `0`; distinguishes `missing_input` vs `invalid_denominator`; flags `|index| > 5.0` as `requires_review`; treats `M > -1.78` strictly as a screening indicator.

---

## 2. Sloan Accrual Analysis (`erp_core/forensics/sloan.py`)
- **Implemented Equations:**
  - `Accrual Ratio = (NI_continuing - CFO) / Avg_Total_Assets` (exact match to Sloan 1996 cash-flow adaptation).
  - `Cash Conversion = CFO / NI_continuing` (`not_meaningful_non_positive_earnings` when `NI_continuing <= 0`).
  - `Cumulative Cash Conversion = Sum(CFO) / Sum(NI_continuing)`.
  - `High-Accrual Streak`: consecutive years with `Accrual Ratio > +0.05`.
- **Checks:** Distinguishes `net_income_continuing` from `net_income_total`; uses average assets `(TA_t + TA_{t-1})/2`; handles zero/negative earnings cleanly.

---

## 3. Piotroski F-Score (`erp_core/forensics/piotroski.py`)
- **Implemented Signals (`F1–F9`):**
  - `F1 (ROA > 0)`, `F2 (CFO > 0)`, `F3 (ROA_t > ROA_{t-1})`, `F4 (CFO > NI_cont)`: Uses `Avg_TA` for `ROA` (matches Piotroski 2000).
  - `F5 (LT_Debt / Avg_TA lower)`: Passes if `lev_t < lev_{t-1}` or both `0.0`.
  - `F6 (Current Ratio higher)`, `F8 (Gross Margin higher)`, `F9 (Asset Turnover Rev / Avg_TA higher)`: Exact match.
  - `F7 (No equity issuance)`: `shares_basic_t <= shares_basic_{t-1}` (fallback `shares_diluted`). *Nuance (LOW):* Reflects net share count change (buybacks vs SBC issuance) rather than gross cash equity issuance.
- **Checks:** Missing signals remain `NaN`; `f_score_total` is emitted only when `9/9` signals are valid, with `f_score_partial` + `signals_available` otherwise.

---

## 4. Altman Z, Z', and Z'' (`erp_core/forensics/altman.py`)
- **Implemented Formulations:**
  - `Z` (`public_manufacturing`): `1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*(MktCap / Total_Liab) + 1.0*X5` (`>2.99` Safe, `1.81–2.99` Grey, `<1.81` Distress).
  - `Z'` (`private_manufacturing`): `0.717*X1 + 0.847*X2 + 3.107*X3 + 0.420*(Book_Eq / Total_Liab) + 0.998*X5`.
  - `Z''` (`non_manufacturing`): `6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*(Book_Eq / Total_Liab)`.
  - `bank / financial`: `not_applicable`.
- **Critical Defect Found in `X4` Input (`D7-03`, HIGH/MEDIUM):** While `altman.py` formulas are mathematically exact, `build_us_universe.py:165` multiplies **split-adjusted** `yfinance` `Close` by **pre-split** SEC `CommonStockSharesOutstanding`, severely understating pre-split `market_cap` (`NVDA` 2021 understated ~40x; `NVDA` 2022 ~10x).

---

## 5. Financial Reality Checks (`erp_core/forensics/reality_checks.py`)
- All 9 rules (`RC-A1/A2`, `RC-B1/B2`, `RC-C1`, `RC-D1`, `RC-E1`, `RC-F1/F2`, `RC-G1/G2`, `RC-H1/H2`, `RC-I1`) use configurable `RealityCheckThresholds` from `config/forensic_universe.yaml`, guard against `NaN`/non-positive denominators, and emit severity (`LOW`/`MEDIUM`/`HIGH`) without accusing misconduct.
- **Defect Impact (`D7-01`):** `CAT` false-positive `RC-B1`, `RC-B2`, and `RC-E1` flags are caused by ingesting `CostOfGoodsAndServicesSold` (`$33M–$49M` Financial Products) instead of `CostOfRevenue` (`$44.8B`).
