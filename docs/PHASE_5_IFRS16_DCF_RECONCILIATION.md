# Phase 5 Final Correction — Adidas (`ADS.DE`) IFRS 16 DCF Reinvestment Reconciliation

**Audit Date:** 2026-12-04  
**Subject:** Adidas AG (`ADS.DE`, IFRS 16, EUR)  
**Status:** **PROVISIONAL** (Method A maintenance-neutral diagnostic reduces Base Gordon Growth from `€301.46/sh` to `€231.62/sh` and Value Driver to `€211.10/sh`; full empirical validation requires Adidas Annual Report Lease Note disclosures not present in the cached `yfinance` extract).

---

## 1. Trace of Existing Calculations & Root Cause of IFRS 16 Mismatch

Tracing `src/fundamentals/ads_normalization.py`, `config/ADS.yaml`, `erp_core/forecast.py`, and `src/pipeline/run_ads_pipeline.py`:

1. **D&A (`da_pct = 4.5%` of revenue):** `ads_normalization.py` maps `da` to `Depreciation And Amortization` (`€1,121.0M` in FY2025, `4.52%` of `€24,811.0M` revenue). Under IFRS 16, this includes **both** PP&E/intangible D&A **and** Right-of-Use (ROU) asset depreciation.
2. **CapEx (`capex_pct = 2.2%` of revenue):** `ads_normalization.py` maps `capex` to `Capital Expenditure` (`€477.0M` in FY2025, `1.92%` of revenue), which reflects cash PP&E (`€363.0M`) and intangible (`€114.0M`) additions only and **excludes** non-cash new lease / ROU asset additions.
3. **Forecast Engine (`erp_core/forecast.py` lines 210–260):**
   - `da = rev * 0.045` (`€1,189.1M` in 2026E to `€1,459.1M` in 2030E)
   - `capex = rev * 0.022` (`€581.3M` in 2026E to `€713.3M` in 2030E)
   - `fcff = nopat + da - capex - d_nwc`
   - `reinvestment_rate = (capex - da + d_nwc) / nopat` → **`-39.4%` (2026E) to `-15.6%` (2030E)** because `da` exceeds `capex` by `2.3%` of revenue (`€607.7M–€745.7M/yr`).
4. **EV-to-Equity Bridge (`src/pipeline/run_ads_pipeline.py` line 105):** Deducts `€2,913.0M` of IFRS 16 lease liabilities inside `net_debt_eur = €4,036.0M` (`€2,643.0M` financial debt + `€2,913.0M` leases − `€1,520.0M` cash & STI).
5. **Inconsistency:** The EV-to-Equity bridge treats leases as debt, while the FCFF numerator adds back full IFRS 16 ROU depreciation without deducting any lease reinvestment (ROU additions). This generates phantom FCFF and inflates the original Base Gordon Growth DCF (`€301.46/sh`, `81.79%` TV share).

---

## 2. Lease Accounting Disclosure Audit (`ADS_DE_*_raw.csv` & `ifrs_official_verification.csv`)

Inspection of all Adidas raw files in `data/external/industry/` confirms:

| Lease Component | FY2022–FY2025 Availability | Observed Values (FY2025, €M) | Additional Disclosure Needed |
|---|---|---|---|
| **Total Lease Liabilities** | **Available** | `€2,913.0M` (`€603.0M` current + `€2,310.0M` non-current) | Verified on balance sheet |
| **Total D&A** | **Available (bundled)** | `€1,121.0M` (`€1,032.0M` Depr. + `€89.0M` Amort.) | Bundled; ROU D&A not separated |
| **PP&E + Intangible CapEx** | **Available** | `€477.0M` (`€363.0M` PP&E + `€114.0M` Intang.) | Excludes ROU additions |
| **ROU Asset Depreciation** | **UNAVAILABLE** | Bundled in `Depreciation` | Adidas Annual Report *Note on Leases / ROU Assets* |
| **ROU Asset Additions (New Leases)** | **UNAVAILABLE** | Absent in `yfinance` CF/BS | Adidas Annual Report *Note on Leases (Additions)* |
| **Lease Principal Repayments** | **UNAVAILABLE** | Absent from `Repayment Of Debt` (`-€500.0M`) | Adidas Annual Report *Consolidated Cash Flow / Lease Note* |
| **Lease Interest Expense** | **UNAVAILABLE** | Bundled in `Interest Expense` (`€228.0M`) / `Interest Paid Cff` (`€220.0M`) | Adidas Annual Report *Note on Finance Costs / Leases* |

---

## 3. Evaluation of Valuation Methodologies

- **Method A (Lease-Inclusive Enterprise Valuation — Selected Framework, Provisional Implementation):**
  - Retains IFRS 16 EBIT/NOPAT, IFRS 16 D&A, and `€2,913.0M` lease liabilities in Net Debt (`€4,036.0M`).
  - Requires ROU asset additions inside reinvestment. Because empirical ROU additions are unavailable, we do **not** invent historical lease additions; instead, we construct a **maintenance-neutral structural diagnostic** (`Cash CapEx + Implied Lease Maintenance = D&A`, i.e., `4.5%` of revenue) and flag the DCF as **PROVISIONAL**.
- **Method B (Pre-IFRS 16-Style Operating Valuation — Rejected / Unsupported by Data):**
  - Cannot be implemented without inventing data: stripping ROU depreciation from EBIT/EBITDA and substituting full operating lease rent requires ROU D&A, lease interest, and lease principal payments (`Rent Expense Supplemental` is `None` for 2024–2025 and reflects only short-term/variable rent in 2022–2023).

---

## 4. Independent Forecast FCFF Reconstruction (`Base`, FY2026E–FY2030E, €M)

### Original Unadjusted Schedule (`da_pct = 4.5%`, `capex_pct = 2.2%`)
| Year | EBIT | NOPAT (25%) | D&A | Cash CapEx | ΔNWC | Original FCFF | Reinv. Rate |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2026E | €2,457.41 | €1,843.05 | €1,189.07 | €581.32 | -€119.22 | €2,570.02 | -39.44% |
| 2027E | €2,912.95 | €2,184.71 | €1,260.41 | €616.20 | €302.63 | €2,526.29 | -15.63% |
| 2028E | €3,339.11 | €2,504.33 | €1,329.73 | €650.09 | €297.02 | €2,886.95 | -15.28% |
| 2029E | €3,723.25 | €2,792.44 | €1,396.22 | €682.60 | €282.24 | €3,223.83 | -15.45% |
| 2030E | €4,052.92 | €3,039.69 | €1,459.05 | €713.31 | €270.71 | €3,514.72 | -15.63% |

### Reconciled Method A Diagnostic (`Cash CapEx + Implied Lease Maintenance = D&A`, `4.5%` of Revenue)
| Year | NOPAT | D&A | Cash CapEx | Implied Lease Maint. (`D&A - CapEx`) | Total Reinv. (`CapEx + Lease`) | ΔNWC | Reconciled FCFF | Reinv. Rate |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 2026E | €1,843.05 | €1,189.07 | €581.32 | €607.75 | €1,189.07 | -€119.22 | **€1,962.27** | -6.47% |
| 2027E | €2,184.71 | €1,260.41 | €616.20 | €644.21 | €1,260.41 | €302.63 | **€1,882.08** | +13.85% |
| 2028E | €2,504.33 | €1,329.73 | €650.09 | €679.64 | €1,329.73 | €297.02 | **€2,207.31** | +11.86% |
| 2029E | €2,792.44 | €1,396.22 | €682.60 | €713.62 | €1,396.22 | €282.24 | **€2,510.21** | +10.11% |
| 2030E | €3,039.69 | €1,459.05 | €713.31 | €745.74 | €1,459.05 | €270.71 | **€2,768.98** | +8.91% |

---

## 5. Valuation Recalculation (`WACC = 8.04%`, `g = 2.50%`, `Net Debt = €4,036.0M`, `178.57M` Shares)

Original outputs in `data/processed/ads/valuation/dcf_summary.csv` are preserved untouched for audit comparison:

| Valuation Run | PV(FCFF) (€M) | PV(TV) (€M) | TV Share of EV | Enterprise Value (€M) | Net Debt (€M) | Equity Value (€M) | Value / Share |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Original Gordon Growth (Unadjusted)** | €10,537.7M | €47,330.3M | 81.79% | €57,868.0M | €4,036.0M | €53,832.0M | **€301.46** |
| **Original Value Driver (`RONIC 14%`)** | €10,537.7M | €33,623.8M | 76.14% | €44,161.6M | €4,036.0M | €40,125.6M | **€224.71** |
| **Method A Diagnostic Gordon (`CapEx+Lease=D&A`)** | €8,108.3M | €37,288.0M | 82.14% | €45,396.2M | €4,036.0M | €41,360.2M | **€231.62** |
| **Method A Diagnostic Value Driver (`RONIC 14%`)** | €8,108.3M | €33,623.8M | 80.57% | €41,732.1M | €4,036.0M | €37,696.1M | **€211.10** |

*Reverse-DCF implied terminal growth for Method A Diagnostic Gordon vs `€165.00` market price = **`0.10%`** (vs `-2.79%` unadjusted).*

### WACC × Terminal Growth Sensitivity (Method A Diagnostic Gordon, EUR/share)
| WACC \ Terminal `g` | `1.5%` | `2.0%` | `2.5%` | `3.0%` | `3.5%` |
|---|---:|---:|---:|---:|---:|
| `7.04%` | €238.55 | €261.03 | €288.47 | €322.70 | €366.60 |
| `7.54%` | €216.56 | €235.05 | €257.21 | €284.25 | €317.99 |
| **`8.04%` (Base)** | **€197.96** | **€213.39** | **€231.62** | **€253.46** | **€280.11** |
| `8.54%` | €182.01 | €195.07 | €210.29 | €228.25 | €249.78 |
| `9.04%` | €168.20 | €179.36 | €192.23 | €207.23 | €224.94 |

---

## 6. Provisional Status & Conclusion

Because empirical **ROU asset additions**, **ROU depreciation**, **lease principal repayments**, and **lease interest** are not separately disclosed in the cached `yfinance` extracts, **the Adidas (`ADS.DE`) DCF remains PROVISIONAL**. The Method A maintenance-neutral diagnostic (`€231.62/sh` Gordon, `€211.10/sh` Value Driver) removes the `-€69.84/sh` phantom-FCFF distortion caused by `D&A > CapEx` without fabricating historical lease additions, and establishes the auditable framework pending ingestion of Adidas's Annual Report Lease Note.
