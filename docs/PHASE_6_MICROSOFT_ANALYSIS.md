# Phase 6 — Microsoft Corporation (`MSFT`) Analysis

**Ticker:** `MSFT` (NASDAQ) | **CIK:** `0000789019` | **Accounting:** US GAAP (`ASC 842`) | **Currency:** USD | **FYE:** June 30  
**Valuation Date:** `2026-11-20` | **Reference Price:** `$484.52` | **Diluted Shares:** `7,453.0M` | **Market Cap:** `$3,611,127.6M`

---

## 1. Data Coverage & SEC EDGAR Provenance
- **Source:** Official SEC EDGAR CompanyFacts JSON (`data/raw/sec/msft_companyfacts.json`), covering **7 consecutive 10-K fiscal years (`FY2020–FY2026`)** in [normalized_msft_financials.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/msft/normalized_msft_financials.csv) (`273` provenance-tagged rows).
- **Documented Disclosure Limitation:** SEC CompanyFacts flattens non-dimensional XBRL facts; segment-level splits (*Productivity & Business Processes*, *Intelligent Cloud*, *More Personal Computing*) are **not** available in CompanyFacts JSON and are documented as `unavailable_in_companyfacts_json` in [msft_segment_limitations.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/msft/industry/msft_segment_limitations.csv) rather than fabricated.

---

## 2. Technology-Specific Economics (`FY2024–FY2026`, `tech_economics.csv`)

| Metric | FY2024 | FY2025 | FY2026 | Analytical Significance |
|---|---:|---:|---:|---|
| **Revenue ($M)** | $245,122.0 | $281,724.0 | $331,839.0 | `+17.79%` YoY growth in FY2026 |
| **Gross Margin** | 69.76% | 68.82% | 67.94% | Slight compression from AI/cloud infrastructure depreciation |
| **Operating Margin (GAAP)** | 44.64% | 45.62% | 46.78% | Strong opex leverage (`R&D` + `S&M` + `G&A` down from 24.0% to 21.2%) |
| **R&D % Revenue** | 12.04% | 11.53% | 10.72% | `$35,562M` R&D investment in FY2026 |
| **S&M % Revenue** | 9.98% | 9.11% | 8.05% | High enterprise sales efficiency |
| **CapEx % Revenue** | 18.14% | 22.91% | **34.94%** | `$115,948M` FY2026 AI/cloud datacenter buildout |
| **FCF Margin (GAAP)** | 30.22% | 25.42% | 20.19% | `$66,987M` FCF (`CFO $182,935M - CapEx $115,948M`) |
| **SBC % Revenue** | 4.38% | 4.25% | 3.74% | `$12,405M` real economic cost / dilution |
| **FCF ex-SBC Margin** | 25.84% | 21.17% | 16.45% | `$54,582M` FCF after deducting SBC |
| **RPO ($M) / RPO-to-Rev** | $275,000M (1.12x) | $375,000M (1.33x) | **$684,000M (2.06x)** | `+82.4%` YoY backlog expansion; high multi-year visibility |

---

## 3. Analytical R&D Capitalization Bridge (`rd_capitalization_reconciliation.csv`)
Kept strictly separate from US GAAP base statements (5-year straight-line amortization):
- **FY2026 Reported GAAP:** `EBIT = $155,237.0M`, `NOPAT = $125,126.8M`, `Invested Capital = $405,838.0M` → **`ROIC = 30.83%`** (year-end IC basis).
- **FY2026 R&D-Adjusted:** `R&D Expense = $35,562.0M`, `Implied Amortization = $26,884.2M` (`+$8,677.8M` EBIT lift → `Adjusted EBIT = $163,914.8M`), `Unamortized R&D Asset = $95,038.8M` (`Adjusted IC = $500,876.8M`) → **`R&D-Adjusted ROIC = 26.71%`**.

---

## 4. Valuation Summary (`USD`, `WACC = 9.14%`, `g = 3.00%`, `Net Debt = -$36,549.0M`)
- **USD WACC (`9.14%`):** US 10Y Treasury `4.92%` (`DGS10`), 5Y Weekly Blume Beta vs `^IXIC` = `0.946`, US ERP `4.50%`, Pre-Tax `Kd` `5.10%`.
- **Base Gordon Growth:** **`$371.02/share`** (`PV(FCFF) = $495.7B`, `PV(TV) = $2,233.0B` [81.8% of EV]).
- **SBC-Adjusted Gordon Growth (`FCFF - SBC`):** **`$333.44/share`**.
- **Value Driver (`RONIC 25%`):** **`$380.79/share`** | **Bear:** **`$231.15/share`** | **Bull:** **`$564.21/share`**.
- **Interpretation:** Near-term AI/cloud CapEx (`32% → 17.5%` of revenue) depresses explicit 5-year FCFF relative to `$484.52` market price, which implies faster AI monetization or lower long-run capital intensity.
