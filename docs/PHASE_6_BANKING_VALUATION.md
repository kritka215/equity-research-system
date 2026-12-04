# Phase 6 — JPMorgan Chase (`JPM`) Banking Valuation Methodology

**Ticker:** `JPM` (NYSE) | **CIK:** `0000019617` | **Accounting:** US GAAP Bank | **Currency:** USD | **FYE:** December 31  
**Valuation Date:** `2026-11-20` | **Reference Price:** `$310.53` | **Ending Common Shares:** `2,696.20M`

---

## 1. Architecture Separation
Banking is implemented in a dedicated package (`erp_core/banking/`), completely separated from industrial FCFF / Enterprise Value DCF (`erp_core/dcf.py`), while reusing `erp_core.market_data` and `erp_core.market_intel` for price/beta/Rf estimation.

---

## 2. Official SEC Normalization & Banking Performance (`FY2022–FY2025`)
Ingested from `data/raw/sec/jpm_companyfacts.json` (`CIK 0000019617`) into [normalized_jpm_financials.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/jpm/normalized_jpm_financials.csv) and [banking_performance.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/jpm/banking_performance.csv):

| Metric | FY2023 | FY2024 | FY2025 |
|---|---:|---:|---:|
| **Net Interest Income ($M)** | $89,267.0 | $92,583.0 | $95,443.0 |
| **Non-Interest Income ($M)** | $68,837.0 | $84,973.0 | $87,004.0 |
| **Total Revenue ($M)** | $158,104.0 | $177,556.0 | $182,447.0 |
| **NIM (on Avg Total Assets)** | 2.37% | 2.35% | 2.26% |
| **ROA** | 1.31% | 1.48% | 1.35% |
| **ROE (Common Equity)** | 16.89% | 18.19% | 16.69% |
| **ROTCE (Tangible Common Equity)** | 20.79% | 21.97% | 19.91% |
| **Cost-to-Income Ratio** | 55.14% | 51.70% | 52.42% |
| **Provision / Net Loans** | 0.72% | 0.81% | 0.97% |
| **CET1 Ratio / RWA** | `unavailable_in_companyfacts_json` | `unavailable_in_companyfacts_json` | `unavailable_in_companyfacts_json` |

---

## 3. Residual Income Valuation (`erp_core/banking/valuation.py`)
- **Cost of Equity (`Ke`):** US 10Y Treasury `4.92%` (`DGS10`) + 5Y Weekly Blume Beta vs `^GSPC` (`1.015`) × US ERP (`4.50%`) = **`9.49%`**.
- **Explicit Assumptions (`config/JPM.yaml`):** 5-year ROE path `[16.5%, 16.0%, 15.5%, 15.2%, 15.0%]`, total capital distribution payout ratio `45.0%` (dividends + buybacks), terminal ROE `14.5%`, terminal growth `3.5%`.
- **Valuation Bridge ([residual_income_summary.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/jpm/valuation/residual_income_summary.csv)):**
  - Starting Common Book Value `BV_0`: **`$342,393.0M`** (`TCE_0 = $288,362.0M`)
  - `PV(Explicit Residual Income, 2026–2030)`: **`$95,069.9M`**
  - `PV(Terminal Residual Income)`: **`$275,006.9M`**
  - **Implied Equity Value:** **`$712,469.8M`** (`2.08x P/BV`) → **`$264.25/share`** vs `$310.53` market price.
- **Sensitivity (`Ke × Terminal ROE`):** Ranges monotonically from `$206.79/sh` (`Ke 10.49%`, `ROE_term 12.5%`) to `$357.15/sh` (`Ke 8.49%`, `ROE_term 16.5%`) in [residual_income_sensitivity.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/jpm/valuation/residual_income_sensitivity.csv).
