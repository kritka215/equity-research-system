# Phase 6 — Hindustan Unilever Limited (`HINDUNILVR.NS`) Analysis

**Ticker:** `HINDUNILVR.NS` (NSE) | **Accounting:** Ind AS (`IND_AS_116`) | **Currency:** INR | **FYE:** March 31  
**Valuation Date:** `2026-11-20` | **Reference Price:** `₹2,052.50` | **Diluted Shares:** `2,349.59M` | **Market Cap:** `₹4,822,533.5M`

---

## 1. Data Coverage & Ind AS Provenance
- **Source:** Cached Ind AS statements (`data/external/industry/HINDUNILVR_NS_*.csv`), covering **4 consecutive fiscal years (`FY2023–FY2026`)** in INR millions, translated to USD via `FRED DEXINUS` (`92.91 INR/USD` latest) in [normalized_hul_financials.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/hindunilvr/normalized_hul_financials.csv).
- **Documented Disclosure Limitations ([hul_disclosure_limitations.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/hindunilvr/industry/hul_disclosure_limitations.csv)):**
  - Historical **Volume-Price-Mix (VPM)** splits are **not disclosed** in standardized Ind AS financial statements and are marked `unavailable` (never fabricated).
  - **Employee benefits expense** is bundled inside other operating expenses in the standardized extract; **Advertising & Promotion (`Selling And Marketing Expense`)** is separately reported (`₹84,630.0M` in FY2026, `13.27%` of revenue).
  - **Long-term financial debt** is absent (`Total Debt = ₹14,780.0M == Capital Lease Obligations = ₹14,780.0M` in FY2026), so `long_term_debt` is derived as `0.0` (`Total Debt - Leases - Current Debt`).

---

## 2. FMCG-Specific Economics (`FY2024–FY2026`, `fmcg_economics.csv`)

| Metric | FY2024 | FY2025 | FY2026 | Analytical Significance |
|---|---:|---:|---:|---|
| **Revenue (₹M)** | ₹609,660.0 | ₹605,730.0 | ₹637,630.0 | `+5.27%` YoY recovery in FY2026 |
| **Gross Margin** | 49.33% | 48.88% | 48.50% | Sensitive to palm oil / crude / packaging input costs |
| **EBIT Margin** | 22.06% | 22.21% | 21.52% | High, resilient FMCG operating profitability |
| **A&P % Revenue** | 13.93% | 13.04% | 13.27% | Sustained brand-building reinvestment |
| **DSO / DIO / DPO (Days)** | 17.9 / 47.5 / 123.9 | 23.0 / 52.0 / 133.4 | 19.3 / 53.2 / 148.1 | Strong distributor/supplier bargaining power |
| **Cash Conversion Cycle** | -58.4 days | -58.3 days | **-75.5 days** | Structural negative working capital |
| **FCF Margin** | 22.95% | 17.52% | 15.12% | `CFO ₹109,990M - CapEx ₹13,610M = ₹96,380M` |
| **Dividend Payout Ratio** | 91.62% | 117.13% | 67.31% | High cash return (FY26 NI `₹150,400M` boosted by exceptional items) |

---

## 3. Input-Cost Sensitivity & VPM Forecast Drivers
- **Input-Cost Sensitivity ([hul_input_cost_sensitivity.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/hindunilvr/industry/hul_input_cost_sensitivity.csv)):** A `+200 bps` COGS shock (`51.50%` base COGS/Rev) reduces gross margin by `-103 bps` at `0%` pass-through vs `-51 bps` at `50%` pass-through.
- **VPM Forecast Drivers (`config/HINDUNILVR.yaml`):** Base case models `4.5%–5.5%` volume + `2.0%–2.5%` price + `0.8%–1.0%` mix (`~7.7%–9.2%` nominal INR growth), explicitly separated as analyst assumptions.

---

## 4. Valuation Summary (`INR`, **PROVISIONAL**)
- **INR WACC (`12.32%`):** India 10Y G-Sec `7.38%` (`INDIRLTLT01STM`), 5Y Weekly Blume Beta vs `^NSEI` = `0.763`, **Provisional** India ERP `6.50%`, `Net Debt = -₹69,310.0M` (net cash).
- **Base Gordon Growth (`g = 5.00%`):** **`₹946.80/share`** (`PV(FCFF) = ₹523.5B`, `PV(TV) = ₹1,631.8B` [75.7% of EV]).
- **Value Driver (`RONIC 35%`):** **`₹829.59/share`** | **Bear:** **`₹613.81/share`** | **Bull:** **`₹1,283.45/share`**.
- **Provisional Status & Market Gap:** Marked `PROVISIONAL_INDIA_ERP_AND_VPM`. At a `12.32%` INR discount rate, a single-stage `5.0%` perpetual growth DCF yields ~`₹947/sh` vs `₹2,052.50` NSE market price (~`45x` P/E), reflecting the market's longer high-RONIC compounding duration assumption rather than an error in the DCF engine.
