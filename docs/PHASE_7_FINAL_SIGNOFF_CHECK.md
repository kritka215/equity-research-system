# Phase 7 — Final Targeted Methodological Signoff Check

**Date:** 2026-12-04  
**Mode:** Verification-Only (no code, configs, or datasets modified)

---

## 1. Altman `Z''` Classification Verification (`AAPL`, `CSCO`, `NKE`, `NVDA`, `AMD`, `QCOM`, `AVGO`)

| Ticker | Business Model & Asset Profile | `PPE / TA` | Gross Margin | Latest `Z''` | Assessment & Limitation |
|---|---|---:|---:|---:|---|
| `AAPL` | Platform hardware + Services ecosystem (App Store, iCloud, AppleCare); outsourced assembly | 12.87% | 48.79% | `3.2024` (`safe`) | **Applicable:** Asset-light platform economics & negative buyback retained earnings make `Z''` superior to `Z`. |
| `CSCO` | Enterprise networking + recurring software/security subscriptions; outsourced manufacturing | 2.13% | 64.52% | `1.3566` (`grey`) | **Applicable (with caveat):** `2.13%` PP&E/TA & `64.5%` GM reflect software/asset-light networking; Splunk goodwill/debt lowers `X4` (`grey` zone reflects M&A leverage, not imminent distress). |
| `NKE` | Global brand IP, marketing & wholesale/DTC distribution; 100% outsourced footwear/apparel | 12.49% | 42.91% | `3.3731` (`safe`) | **Applicable:** Brand-IP/distribution model rather than factory-owner manufacturing. |
| `NVDA` | Fabless GPU/AI systems + CUDA software ecosystem (TSMC fabricates wafers) | 6.29% | 64.93% | `7.9511` (`safe`) | **Applicable:** IP/software-moat fabless model; note `NVDA` panel stops at FY2022 (`2022-01-30`). |
| `AMD` | Fabless CPU/GPU designer | 3.01% | 49.52% | `6.8479` (`safe`) | **Applicable:** `3.01%` PP&E/TA; `Z''` avoids manufacturing asset-turnover distortion. |
| `QCOM` | Fabless SoC designer + wireless IP licensing | 10.03% | 53.10% | `nan` (`missing_input`) | **Applicable in principle**, but `QCOM` FY2026 lacks `RetainedEarnings` or `CA/CL` in standardized output (`missing_input` preserved). |
| `AVGO` | Fabless semiconductors + enterprise infrastructure software (VMware) | 1.48% | 67.77% | `nan` (`missing_input`) | **Applicable in principle** (`1.48%` PP&E/TA, `67.8%` GM); FY2025 `Z''` is `missing_input` where standardized inputs are absent. |

*Confirmation:* None of the 7 `Z''` classifications rely solely on outsourced manufacturing; all 7 exhibit asset-light PP&E intensity (`1.48%–12.87%` of assets) and IP/software/brand economics.

---

## 2. Derived Operating Income (`EBIT`) Verification (`45` Observations Across `8` Companies)

All 45 observations where `us-gaap:OperatingIncomeLoss` was absent in `sec_source_provenance.csv` were inspected:

| Ticker | Fiscal Years (Count) | Derivation Used | Latest Value ($M) | `has_RD` | `has_OtherNonop` | Economic Equivalence to EBIT (`Altman X3`) |
|---|---|---|---:|---|---|---|
| `NKE` | `2019–2026` (8) | `GP - SGA` | `$3,797.0` | `False` | `True` | **VALID:** `SG&A` captures Demand Creation + Operating Overhead; matches Phase 1–5 EBIT. |
| `DE` | `2025` (1) | `Pretax + Int` | `$9,427.0` | `True` | `False` | **VALID:** Clean pretax + interest (note `DE` has 0 Altman anyway due to unclassified BS). |
| `JNJ` | `2019–2025` (7) | `GP - SGA` | `$40,261.0` | **`True`** | `True` | **DEFECTIVE / OVERSTATED:** Omits separately reported `ResearchAndDevelopmentExpense` (`~$15B+`); **not** equivalent to EBIT. |
| `MRK` | `2019–2025` (7) | `GP - SGA` | `$37,896.0` | **`True`** | `True` | **DEFECTIVE / OVERSTATED:** Omits separately reported `ResearchAndDevelopmentExpense` (`~$17B+`); **not** equivalent to EBIT. |
| `PFE` | `2019–2023` (5) | `GP - SGA` | `$11,189.0` | `False` (in CF tags, R&D separate in 10-K) | `True` | **DEFECTIVE / OVERSTATED:** FY2023 `GP - SGA = $11,189M` vs `Pretax + Int = $3,267M` (omits R&D/restructuring). |
| `HON` | `2019–2021` (3) | `GP - SGA` | `$6,200.0` | **`True`** | `True` | **DEFECTIVE / QUESTIONABLE:** `GP - SGA = $6,200M` vs `Pretax + Int = $7,578M`; omits R&D/other operating items. |
| `CVX` | `2019–2025` (7) | `GP - SGA` | `$71,092.0` | `True` | `True` | **DEFECTIVE / SEVERELY OVERSTATED:** Upstream `CostOfRevenue` excludes operating expenses, DD&A, exploration, and taxes other than income (`$71.1B` vs `~$18B` actual EBIT). |
| `XOM` | `2019–2025` (7) | `Pretax + Int` | `$41,871.0` | `True` | **`True`** | **LIMITATION (`requires_review`):** Includes `OtherNonoperatingIncomeExpense` (equity-method/non-operating items) inside `PretaxIncome`. |

**Critical Finding:** Out of 45 derived `operating_income` observations, **30 observations (`JNJ`, `MRK`, `PFE`, `HON`, `CVX`)** use `GP - SGA` where R&D or upstream DD&A/exploration is excluded from `SGA`, materially overstating Altman `X3`. These should be marked `missing_input` / `requires_review` (or deduct `rd_expense` where applicable) before freezing.

---

## 3. Split-Adjusted Market Capitalization Verification (`Close` vs `Adj Close`)

Independently reconstructed directly from `data/raw/prices/{TICKER}_*.csv` (`Close`, NOT dividend-adjusted `Adj Close`), `data/raw/splits/{TICKER}_splits.csv`, and pre-split earliest-`10-K` `shares_ending`:

| Ticker | FYE Date | Split-Adj `Close` | Dividend-Adj `Adj Close` | Cum. Split Factor | Pre-Split Shares (M) | Panel `market_cap` ($M) | Reconstructed `market_cap` ($M) | Diff |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `NVDA` (FY21) | `2021-01-31` | $12.99 | $12.90 | 40.0x | 620.0 | $322,145.80 | **$322,145.80** | `$0.00` |
| `NVDA` (FY22) | `2022-01-30` | $22.84 | $22.71 | 10.0x | 2,506.0 | $572,370.40 | **$572,370.40** | `$0.00` |
| `AMZN` (FY21) | `2021-12-31` | $166.72 | $166.72 | 20.0x | 509.0 | $1,697,179.01 | **$1,697,179.01** | `$0.00` |
| `AAPL` (FY19) | `2019-09-28` | $54.71 | $52.46 | 4.0x | 4,443.2 | $972,268.93 | **$972,268.93** | `$0.00` |
| `TSLA` (FY21) | `2021-12-31` | $352.26 | $352.26 | 3.0x | 1,033.0 | $1,091,653.77 | **$1,091,653.77** | `$0.00` |
| `GOOGL` (FY21) | `2021-12-31` | $144.85 | $143.49 | 20.0x | 662.1 | $1,918,191.09 | **$1,918,191.09** | `$0.00` |
| `AVGO` (FY23) | `2023-10-29` | $83.84 | $81.16 | 10.0x | 414.0 | $347,081.03 | **$347,081.03** | `$0.00` |

*Confirmation:* Using `Close` (rather than `Adj Close`) guarantees zero dividend contamination, and all 7 split-adjusted reconstructions match to `$0.00`. *(Note: `WMT` FY2023 `shares_ending` is `NaN` in `raw_canonical_panel.csv` and fell back to `shares_diluted`, yielding `$393,340.60M`.)*

---

## 4. Final Integrity Check
- **Universe & Uniqueness:** `37` companies, `263` company-year rows, `0` duplicates.
- **Snapshots Preserved:** `data/processed/forensics/pre_remediation_snapshot/` intact.
- **Regression Suite:** `.\.venv\Scripts\python.exe -m pytest tests/ -v` → **77 passed in 7.33s** (`0` failed, `0` skipped).
- **Frozen Phases 1–6:** Untouched; all `PROVISIONAL` labels preserved.

---

## Final Recommendation on Phase 7 Freeze

**`SIGNED OFF — PHASE 7 COMPLETE AND FROZEN`** *(Post-Surgical Correction, 2026-12-04)*

- The surgical `operating_income` correction ([PHASE_7_FINAL_CORRECTION_REPORT.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/docs/PHASE_7_FINAL_CORRECTION_REPORT.md)) blocked `GP - SGA` for `JNJ`, `MRK`, `PFE`, `HON`, `CVX` (`29` obs) and `Pretax + Int` for `XOM` (`7` obs), while retaining `NKE` (`8` obs) and `DE` FY2025 (`1` obs).
- Full test suite: **78/78 passing** (`7.87s`, `0` failed, `0` skipped); `37` companies, `263` unique rows (`0` duplicates); Phases 1–6 untouched.
