# Phase 5 — Multi-Company Validation & Post-Implementation Financial Methodology Audit (`NKE` vs `ADS.DE`)

**Audit Date:** 2026-12-04  
**Scope:** Independent verification of Adidas (`ADS.DE`) IFRS 16 debt reconciliation, IFRS 16 vs US GAAP ASC 842 comparability, working capital methodology, free cash flow comparability, independent Adidas EUR DCF reconstruction & sensitivity, and frozen Phase 1–4 protection.

---

## 1. IFRS 16 Debt Reconciliation (`ADS.DE`, FY2025 Ended `2025-12-31`)

Verified directly against `data/external/industry/ADS_DE_balance_sheet_raw.csv` (`2025-12-31`) and `data/processed/ads/performance_derived.csv`:

| Balance Sheet Component | Raw Source Line (`ADS_DE_balance_sheet_raw.csv`) | Amount (€M) | Audit Note |
|---|---|---:|---|
| Current financial debt | `Current Debt` | €646.0M | Short-term borrowings excluding lease obligations |
| Long-term financial debt | `Long Term Debt` | €1,997.0M | Non-current financial borrowings excluding leases |
| **Total Financial Debt (ex-Leases)** | `fin_debt` (`Current + Long Term Debt`) | **€2,643.0M** | Pure interest-bearing financial debt |
| Current lease liabilities | `Current Capital Lease Obligation` | €603.0M | Current portion of IFRS 16 lease obligations |
| Non-current lease liabilities | `Long Term Capital Lease Obligation` | €2,310.0M | Non-current IFRS 16 lease obligations |
| **Total Lease Liabilities** | `lease_liabilities` (`Capital Lease Obligations`) | **€2,913.0M** | `€603.0M + €2,310.0M` |
| **Total Debt (incl. Leases)** | `Total Debt` (`total_debt`) | **€5,556.0M** | `€2,643.0M + €2,913.0M` (`€1,249.0M` current + `€4,307.0M` non-current) |
| Cash & cash equivalents | `Cash And Cash Equivalents` | €1,330.0M | Unrestricted cash |
| Other short-term investments | `Other Short Term Investments` | €190.0M | Liquid short-term investments |
| **Total Cash & Short-Term Investments** | `Cash Cash Equivalents And Short Term Investments` | **€1,520.0M** | `€1,330.0M + €190.0M` |
| **Net Debt (incl. Leases, Cash + STI)** | `net_debt` (`Total Debt - Cash & STI`) | **€4,036.0M** | **`€5,556.0M - €1,520.0M`** |
| *Memo: Ex-Leases Financial Net Debt* | `fin_debt - cash_and_sti` | *€1,123.0M* | `€2,643.0M - €1,520.0M` |

**Audit Clarifications:**
1. `€5,556.0M` is **Total Debt including IFRS 16 lease liabilities** (`€2,643.0M` financial debt + `€2,913.0M` lease liabilities), NOT pure financial debt alone. Wording in `valuation_report.md` / handover documentation has been clarified so lease liabilities are never conflated with pure financial borrowings.
2. The raw `yfinance` extract also contains a `Net Debt` line of `€1,313.0M` (`€2,643.0M` financial debt minus `€1,330.0M` cash & equivalents), which excludes both `€2,913.0M` lease liabilities and `€190.0M` short-term investments. Our platform uses `€4,036.0M` (`Total Debt - Cash & STI`) consistently with `include_leases_in_debt: true` in `config/ADS.yaml`.

---

## 2. IFRS 16 vs US GAAP ASC 842 Comparability (`NKE` vs `ADS.DE`, FY2025)

Because Nike reports under **US GAAP (ASC 842)** (`FY2025` ended `2025-05-31`, `include_leases_in_debt: false`) while Adidas reports under **IFRS 16** (`FY2025` ended `2025-12-31`, `include_leases_in_debt: true`), reported operating and leverage ratios are **not directly comparable without lease harmonization**. Reported figures are preserved intact alongside harmonized comparisons in `data/processed/cross_company/nke_vs_ads_comparison.csv`:

| Metric (FY2025) | Nike (`NKE`, US GAAP) | Adidas (`ADS.DE`, IFRS 16) | Harmonized / Adjusted Comparison & Audit Assessment |
|---|---:|---:|---|
| **EBIT Margin (Reported)** | 7.99% (`$3,702M`) | 8.29% (`€2,056M`) | **Near-comparable (small IFRS 16 lift):** IFRS 16 excludes the implicit lease-interest component (`~€228M` total interest expense vs `$389M` NKE) from EBIT, whereas ASC 842 expenses total operating lease rent in SG&A/COGS. |
| **EBITDA Margin (Reported)** | 9.67% (`$4,477M`) | 12.80% (`€3,177M`) | **NOT directly comparable:** IFRS 16 adds back ROU asset depreciation inside `€1,121M` D&A (`4.52%` of revenue), whereas NKE (`$775M` D&A, `1.67%` of revenue) expenses operating lease rent above EBITDA. |
| **ROIC (Reported)** | 25.80% | 16.91% | **Basis mismatch:** NKE `invested_capital` (`$12,023M`) excludes `$3,052M` ASC 842 lease liabilities; ADS `invested_capital` (`€9,812M`) includes `€2,913M` IFRS 16 lease liabilities. Including `$3,052M` leases in NKE year-end invested capital (`$15,075M`) lowers NKE ROIC (unadjusted NOPAT) to ~20.3%. |
| **Net Debt / EBITDA (Reported)** | -0.27x (`-$1,190M`) | 1.27x (`€4,036M`) | **NOT directly comparable:** NKE excludes `$3,052M` leases; ADS includes `€2,913M` leases in debt and ROU D&A in EBITDA. |
| **Net Debt (incl. Leases) / Reported EBITDA** | **+0.42x** (`+$1,862M`) | **1.27x** (`€4,036M`) | **Harmonized numerator:** Adding NKE's `$3,052M` ASC 842 lease liabilities flips NKE from net cash to `+0.42x` (EBITDA denominator still differs due to IFRS 16 ROU D&A). |
| **Ex-Lease Financial Net Debt / Reported EBITDA** | -0.27x (`-$1,190M`) | 0.35x (`€1,123M`) | **Ex-lease debt numerator:** Lower bound on ex-lease ADS leverage because ROU D&A is not separately stripped from `€3,177M` EBITDA in the cached extract. |
| **CapEx / D&A (Reported)** | 55.48% (`$430M / $775M`) | 42.55% (`€477M / €1,121M`) | **NOT directly comparable:** ADS D&A includes IFRS 16 ROU depreciation, while `capex` (`€477M`) captures PP&E/intangibles only and excludes new lease ROU additions. |
| **FCF Margin (Reported)** | 7.06% (`$3,268M`) | 1.10% (`€274M`) | **NOT directly comparable:** See Section 4 below (`Interest Paid Cff = -€220M` and lease principal repayments sit in CFF under IFRS 16). |

---

## 3. Working Capital Metrics Audit (`DIO`, `DSO`, `DPO`, `CCC`)

Verified in `erp_core/performance.py` (`working_capital`, lines 98–124):
- **Formula & Convention:** Both `NKE` and `ADS.DE` execute the identical `erp_core.performance.working_capital(d, basis="year_end", days=365)` implementation:
  - `DSO = (receivables / revenue) * 365`
  - `DIO = (inventory / cost_of_revenue) * 365`
  - `DPO = (accounts_payable / cost_of_revenue) * 365`
  - `CCC = DSO + DIO - DPO`
- **FY2025 Verified Outputs:**
  - `NKE` (`2025-05-31`): DSO `37.2` days, DIO `103.1` days, DPO `47.9` days, CCC `92.4` days (`TWC/Rev = 18.85%`).
  - `ADS.DE` (`2025-12-31`): DSO `38.8` days, DIO `177.3` days, DPO `88.5` days, CCC `127.6` days (`TWC/Rev = 22.40%`).
- **Audit Findings:**
  1. **Year-end vs average balances:** `basis="year_end"` is used consistently for both companies (aligned with `erp_core/forecast.py` working-capital projection drivers) and avoids losing `FY2022` for Adidas due to missing `FY2021` opening balance sheets.
  2. **Fiscal Calendar Offset:** `NKE` reflects a `May 31` balance-sheet snapshot (`2025-05-31`) whereas `ADS.DE` reflects a `Dec 31` year-end snapshot (`2025-12-31`), a 7-month asynchronous offset.

---

## 4. Free Cash Flow Comparability Audit (`IFRS 16` vs `US GAAP`)

Verified against `data/external/industry/ADS_DE_cashflow_raw.csv` (`2025-12-31`) and `data/processed/nke/performance_derived.csv` (`2025-05-31`):

| Cash Flow Line (FY2025) | Nike (`NKE`, US GAAP, $M) | Adidas (`ADS.DE`, IFRS 16, €M) | Audit Finding |
|---|---:|---:|---|
| Revenue | $46,309.0M | €24,811.0M | Local currency |
| Operating Cash Flow (`CFO`, reported) | $3,698.0M | €751.0M | ADS working capital outflow `-€2,043.0M` |
| Capital Expenditures (`CapEx`) | -$430.0M | -€477.0M | PP&E + intangible additions |
| **Free Cash Flow (Reported, `CFO - |CapEx|`)** | **$3,268.0M (7.06%)** | **€274.0M (1.10%)** | **Not directly comparable** |
| Interest Paid in CFF (`Interest Paid Cff`) | $0M (in CFO) | -€220.0M (in CFF) | IFRS 16 permits interest paid in CFF; US GAAP requires CFO |
| **Interest-Paid-Adjusted CFO (`CFO - |Int Paid|`)** | $3,698.0M | **€531.0M** | Harmonizes interest classification |
| **Interest-Paid-Adjusted FCF (Proxy)** | **$3,268.0M (7.06%)** | **€54.0M (0.22%)** | `€531.0M - €477.0M = €54.0M` |
| Debt / Lease Principal Repayments in CFF | Operating rent in CFO | `-€500.0M` (`Repayment Of Debt`) | Lease principal repayments sit in CFF and are **not separately itemized** from debt repayment in the cached `yfinance` extract |

**Conclusion:** Reported FCF margin (`1.10%` vs `7.06%`) is **not comparable** across accounting standards. Reclassifying `-€220.0M` of interest paid into CFO reduces Adidas's FY2025 FCF from `€274.0M` (`1.10%`) to **`€54.0M` (`0.22%`)**; deducting IFRS 16 lease principal repayments (embedded inside `-€500.0M` `Repayment Of Debt`) would reduce Adidas's US-GAAP-equivalent FCF further.

---

## 5. Adidas (`ADS.DE`) DCF Independent Validation (`EUR`)

### 5.1 WACC & DCF Reconstruction (`2026-11-20`, `erp_core.dcf` Stub + Mid-Year Convention)
- **WACC Inputs (`config/ADS.yaml`):**
  - Risk-Free Rate (German 10Y Bund, `IRLTLT01DEM156N`): `3.416%`
  - Equity Beta (5Y Weekly Blume Beta vs `^GDAXI`): `1.167` (Raw = `1.250`)
  - Equity Risk Premium (Germany, **provisional**): `4.75%` → **Cost of Equity (`Ke`) = `8.96%`**
  - Pre-Tax EUR Cost of Debt (**provisional**): `4.20%`, Tax Rate `25.0%` → **After-Tax `Kd` = `3.15%`**
  - Capital Structure Weights (`Mcap = €29,464.05M` at `€165.00 × 178.57M` shares; `Total Debt incl. Leases = €5,556.0M`): `We = 84.13%`, `Wd = 15.87%` → **WACC = `8.04%`** (`0.080385` unrounded)
- **Base Forecast FCFF (`data/processed/ads/forecasting/fcff_schedule.csv`):**
  - `2026: €2,570.0M` | `2027: €2,526.3M` | `2028: €2,887.0M` | `2029: €3,223.8M` | `2030: €3,514.7M`
- **Valuation Bridge (`data/processed/ads/valuation/dcf_summary.csv`):**
  - **Gordon Growth (`g = 2.50%`, Base):** `PV(FCFF) = €10,537.7M`, `PV(TV) = €47,330.3M` (**81.79% of EV**), `EV = €57,868.0M`, `Net Debt = €4,036.0M`, `Equity = €53,832.0M` → **`€301.46/share`** (vs `€165.00` market price; Reverse-DCF implied `g = -2.79%`).
  - **Value Driver (`RONIC = 14.0%`, `g = 2.50%`):** `PV(FCFF) = €10,537.7M`, `PV(TV) = €33,623.8M` (**76.14% of EV**), `EV = €44,161.6M`, `Equity = €40,125.6M` → **`€224.70/share`**.
  - **Bear Case (`WACC 8.54%`, `g 2.0%`):** **`€151.18/share`** | **Bull Case (`WACC 7.54%`, `g 3.0%`):** **`€498.97/share`**.
- **Critical Methodological Caveat (Why Gordon Growth Exceeds Value Driver & Provisional Status):** Because IFRS 16 D&A (`€1,189.1M` to `€1,459.1M`) includes ROU asset depreciation while forecast CapEx (`€581.3M` to `€713.3M`) models PP&E/intangibles only, forecast `reinvestment_rate` is negative (`-39.4%` in 2026 to `-15.6%` in 2030). This inflates terminal FCFF (`€3,514.7M` vs NOPAT `€3,039.7M`) and pushes Gordon Growth TV to **81.8% of EV**. Under the **Method A Maintenance-Neutral Diagnostic (`CapEx + Implied Lease Maintenance = D&A`, see [PHASE_5_IFRS16_DCF_RECONCILIATION.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_5_IFRS16_DCF_RECONCILIATION.md))**, Gordon Growth drops `-€69.84/sh` to **`€231.62/share`** (`82.14%` TV share) and Value Driver (`RONIC 14%`) drops to **`€211.10/share`**. Because empirical ROU additions and ROU depreciation are absent from the cached `yfinance` extracts, **the Adidas DCF remains PROVISIONAL**.

### 5.2 WACC × Terminal Growth Sensitivity (`dcf_sensitivity.csv`, EUR/share)
| WACC \ Terminal `g` | `1.5%` | `2.0%` | `2.5%` | `3.0%` | `3.5%` |
|---|---:|---:|---:|---:|---:|
| `7.04%` | €310.27 | €338.81 | €373.64 | €417.09 | €472.81 |
| `7.54%` | €282.36 | €305.83 | €333.95 | €368.28 | €411.10 |
| **`8.04%` (Base)** | **€258.73** | **€278.33** | **€301.46** | **€329.19** | **€363.02** |
| `8.54%` | €238.49 | €255.06 | €274.37 | €297.18 | €324.51 |
| `9.04%` | €220.95 | €235.12 | €251.45 | €270.49 | €292.97 |

### 5.3 Sensitivity to Provisional Inputs (`Germany ERP` & `Pre-Tax EUR Cost of Debt`)
Both Germany ERP (`4.75%`) and EUR pre-tax debt cost (`4.20%`) remain **explicitly provisional** in `config/ADS.yaml`:

| Provisional Germany ERP (`Kd = 4.20%`) | `Ke` | WACC | PV(TV) (€M) | TV Share of EV | Implied Value / Share |
|---|---:|---:|---:|---:|---:|
| `4.00%` | 8.08% | 7.30% | €56,157.8M | 84.0% | €351.75 |
| `4.25%` | 8.38% | 7.55% | €52,926.7M | 83.3% | €333.37 |
| `4.50%` | 8.67% | 7.79% | €50,000.8M | 82.5% | €316.70 |
| **`4.75%` (Provisional Base)** | **8.96%** | **8.04%** | **€47,339.6M** | **81.8%** | **€301.51** |
| `5.00%` | 9.25% | 8.28% | €44,909.2M | 81.1% | €287.62 |
| `5.25%` | 9.54% | 8.53% | €42,681.3M | 80.3% | €274.87 |
| `5.50%` | 9.83% | 8.77% | €40,632.2M | 79.6% | €263.12 |

| Provisional Pre-Tax EUR `Kd` (`ERP = 4.75%`) | After-Tax `Kd` | WACC | PV(TV) (€M) | TV Share of EV | Implied Value / Share |
|---|---:|---:|---:|---:|---:|
| `3.50%` | 2.63% | 7.95% | €48,215.2M | 82.0% | €306.51 |
| `3.85%` | 2.89% | 8.00% | €47,774.0M | 81.9% | €304.00 |
| **`4.20%` (Provisional Base)** | **3.15%** | **8.04%** | **€47,339.6M** | **81.8%** | **€301.51** |
| `4.55%` | 3.41% | 8.08% | €46,911.8M | 81.7% | €299.07 |
| `5.00%` | 3.75% | 8.13% | €46,371.3M | 81.5% | €295.98 |
| `5.50%` | 4.12% | 8.19% | €45,783.0M | 81.3% | €292.62 |

*(Note: Minor €0.05/sh difference vs `€301.46` at base reflects rounded Blume beta `1.167` in the sensitivity loop vs unrounded `1.1670...` in `run_ads_pipeline.py`.)*

---

## 6. Frozen Phase 1–4 Protection & Regression Verification — **PASS**
- **Zero Frozen Modules Modified:** `erp_core/` modules and `data/processed/nke/` outputs remain untouched.
- **Full Test Suite:** Executed `pytest tests/ -v` (**44/44 passing**, 0 failures, 0 skipped).
