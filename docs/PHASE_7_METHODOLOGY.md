# Phase 7 — Forensic Accounting Methodology

**Date:** 2026-12-04  
**Modules:** `erp_core/forensics/` (`beneish.py`, `sloan.py`, `piotroski.py`, `altman.py`, `reality_checks.py`)

---

## 1. Beneish M-Score (`beneish.py`)
$$M = -4.84 + 0.920\text{DSRI} + 0.528\text{GMI} + 0.404\text{AQI} + 0.892\text{SGI} + 0.115\text{DEPI} - 0.172\text{SGAI} + 4.679\text{TATA} - 0.327\text{LVGI}$$
- `DSRI = (AR_t / Rev_t) / (AR_{t-1} / Rev_{t-1})`
- `GMI = (GP_{t-1} / Rev_{t-1}) / (GP_t / Rev_t)`
- `AQI = [1 - (CA_t + PPE_t)/TA_t] / [1 - (CA_{t-1} + PPE_{t-1})/TA_{t-1}]`
- `SGI = Rev_t / Rev_{t-1}`
- `DEPI = [Dep_{t-1}/(PPE_{t-1}+Dep_{t-1})] / [Dep_t/(PPE_t+Dep_t)]`
- `SGAI = (SGA_t / Rev_t) / (SGA_{t-1} / Rev_{t-1})`
- `TATA = (NI_{cont,t} - CFO_t) / TA_t`
- `LVGI = [(STD_t + LTD_t)/TA_t] / [(STD_{t-1} + LTD_{t-1})/TA_{t-1}]`
- **Screening Threshold:** `M > -1.78` (`elevated_manipulation_risk_indicator`; statistical screening indicator only, never proof of manipulation). Requires consecutive fiscal years (`fy_t - fy_{t-1} == 1`).

---

## 2. Sloan Accrual Analysis (`sloan.py`)
- `Accrual Ratio = (NI_continuing - CFO) / Average Total Assets`
- `Cash Conversion = CFO / NI_continuing` (flagged `not_meaningful_non_positive_earnings` when `NI_continuing <= 0`)
- `Cumulative Cash Conversion = Sum(CFO) / Sum(NI_continuing)`
- `High-Accrual Persistence`: consecutive years with `Accrual Ratio > +5.0%`.

---

## 3. Piotroski F-Score (`piotroski.py`)
9 binary signals (`1` pass, `0` fail, `NaN` missing — never silent zero):
- **Profitability:** `F1` (`ROA > 0`), `F2` (`CFO > 0`), `F3` (`ROA_t > ROA_{t-1}`), `F4` (`CFO > NI_continuing`).
- **Leverage & Liquidity:** `F5` (`LT_Debt/Avg_TA` lower), `F6` (`Current Ratio` higher), `F7` (`Shares_t <= Shares_{t-1}`).
- **Operating Efficiency:** `F8` (`Gross Margin` higher), `F9` (`Asset Turnover` higher).
- `f_score_total` emitted only when `9/9` signals are valid; otherwise `f_score_partial` + `signals_available` (`partial` status).

---

## 4. Altman Z-Score (`altman.py`)
- **Public Manufacturing (`Z`):** `1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4_mkt + 1.0*X5` (`>2.99` Safe, `1.81–2.99` Grey, `<1.81` Distress). Uses historical point-in-time FYE `market_cap`.
- **Private Manufacturing (`Z'`):** `0.717*X1 + 0.847*X2 + 3.107*X3 + 0.420*X4_book + 0.998*X5` (`>2.90` Safe, `1.23–2.90` Grey, `<1.23` Distress).
- **Non-Manufacturing (`Z''`):** `6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*X4_book` (`>2.60` Safe, `1.10–2.60` Grey, `<1.10` Distress).
- **Banks / Financials:** Returns `not_applicable`.

---

## 5. Financial Reality Checks (`reality_checks.py`)
Configurable thresholds (`RealityCheckThresholds` in `config/forensic_universe.yaml`): `RC-A1/A2` (AR vs Rev / DSO), `RC-B1/B2` (Inventory vs COGS / DIO), `RC-C1` (Cash Conversion `< 0.70x`), `RC-D1` (Margin vs Cash Divergence), `RC-E1` (CCC `+15d`), `RC-F1/F2` (Asset / Goodwill+Intangibles Growth), `RC-G1/G2` (Interest Coverage `< 2.5x` / Debt Growth), `RC-H1/H2` (SBC `> 5%` / Dilution `> 3%`), `RC-I1` (ETR Swing `> 10pp`).
