# Phase 7 — Final Surgical Correction Report (Derived Operating Income)

**Date:** 2026-12-04  
**Pre-Correction Snapshot Preserved At:** `data/processed/forensics/pre_correction_snapshot/`  
**Pre-Remediation Snapshot Preserved At:** `data/processed/forensics/pre_remediation_snapshot/`  
**Regression Result:** **78/78 passing** (`pytest tests/ -v`, `7.87s`, 0 failed, 0 skipped)

---

## 1. Root Cause & Surgical Correction
`src/forensics/build_us_universe.py` previously derived `operating_income = GrossProfit - SGA` whenever `OperatingIncomeLoss` was absent, and `Pretax + InterestExpense` whenever both were present. That produced overstated or non-operating-contaminated EBIT for companies that report `ResearchAndDevelopmentExpense` separately (`JNJ`, `MRK`, `PFE`, `HON`), omit upstream DD&A/exploration from `CostOfRevenue` (`CVX`), or report material `OtherNonoperatingIncomeExpense` (`XOM`).

**Implemented Helper (`derive_operating_income_safely` in `src/forensics/build_us_universe.py:79-111`):**
1. **`valid_reported` (`218` obs):** `us-gaap:OperatingIncomeLoss` reported directly.
2. **`valid_derived_gp_sga` (`8` obs — `NKE` FY2019–FY2026):** Permitted only when R&D is not separately reported anywhere in the company's 10-K history and `sector != "Energy & Materials"`.
3. **`valid_derived_pretax_int` (`1` obs — `DE` FY2025):** Permitted only when `OtherNonoperatingIncomeExpense` is absent across the company's 10-K history.
4. **`requires_review_excluded_rd_or_upstream_opex` (`29` obs — `JNJ` 7, `MRK` 7, `PFE` 5, `HON` 3, `CVX` 7):** `operating_income` preserved as `NaN` (`missing_input` in downstream Altman `X3`).
5. **`requires_review_nonoperating_contamination` (`7` obs — `XOM` 7):** `operating_income` preserved as `NaN` (`missing_input` in downstream Altman `X3`).

---

## 2. Before / After Operating Income & Altman Coverage

| Ticker | Fiscal Years Affected | Before `operating_income` | After `operating_income` (`operating_income_status`) | Altman Valid Years (Before → After) |
|---|---|---|---:|---:|
| `NKE` | `2019–2026` (8) | `GP - SGA` (FY26 `$3,797M`) | **`GP - SGA` retained** (`valid_derived_gp_sga`) | `8 → 8` |
| `DE` | `2025` (1) | `Pretax + Int` (`$9,427M`) | **`Pretax + Int` retained** (`valid_derived_pretax_int`) | `0 → 0` *(unclassified BS)* |
| `JNJ` | `2019–2025` (7) | `GP - SGA` (`$32.1B–$40.3B`) | **`NaN`** (`requires_review_excluded_rd_or_upstream_opex`) | `7 → 0` |
| `MRK` | `2019–2025` (7) | `GP - SGA` (`$37.9B` FY25) | **`NaN`** (`requires_review_excluded_rd_or_upstream_opex`) | `7 → 0` |
| `PFE` | `2019–2023` (5) | `GP - SGA` (`$11.2B` FY23) | **`NaN`** (`requires_review_excluded_rd_or_upstream_opex`) | `5 → 0` |
| `HON` | `2019–2021` (3) | `GP - SGA` (`$6.2B` FY21) | **`NaN`** (`requires_review_excluded_rd_or_upstream_opex`) | `7 → 4` *(FY22–25 reported)* |
| `CVX` | `2019–2025` (7) | `GP - SGA` (`$71.1B` FY25) | **`NaN`** (`requires_review_excluded_rd_or_upstream_opex`) | `7 → 0` |
| `XOM` | `2019–2025` (7) | `Pretax + Int` (`$41.9B` FY25) | **`NaN`** (`requires_review_nonoperating_contamination`) | `7 → 0` |

- **Universe Altman Coverage:** `236 → 200` valid company-year observations (reflecting data-quality preservation, **not** financial deterioration). Zero-Altman companies: `CVX`, `DE`, `JNJ`, `MRK`, `PFE`, `VZ`, `XOM` (`7`).
- **Frozen Phases 1–6:** Untouched; all `PROVISIONAL` labels on `ADS.DE` and `HINDUNILVR.NS` preserved.
