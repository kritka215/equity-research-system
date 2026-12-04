# Phase 11 — Live Browser & Automated Validation Report (`PHASE_11_VALIDATION_REPORT.md`)

**Date:** 2026-12-04  
**Branch:** `frontend`

---

## 1. Automated Test Suite Results
- **Backend `pytest` (`.\.venv\Scripts\python.exe -m pytest tests/ -q`):** **122 passed**, 1 warning (25.87s) — including 4 tests in `tests/test_api_adapter.py` covering multi-archetype loading, forecast scenario splitting, and assumption-register reconciliation.
- **Frontend Vitest (`npm test`):** **3 test files, 6 tests passed**:
  - `src/__tests__/format.test.ts` (2 tests — currencies, `%`, `x`, `days`, DuPont units)
  - `src/__tests__/analytics.test.ts` (2 tests — forecast & valuation synthesis)
  - `src/__tests__/statements_insights.test.ts` (2 tests — 3-statement Common-Size/YoY/reconciliations + multi-factor insight engine)
- **TypeScript & Production Build (`npx tsc --noEmit && npm run build`):** Exited with code `0`.

---

## 2. Live Browser Validation Across 5 Mandatory Companies (`http://localhost:3000`, 1440×900)
- **Console Errors:** `0` across all 5 companies.
- **Failed HTTP Requests (`>= 400`):** `0` across all 5 companies.

| Company | Currency / Archetype | Verified Capabilities | Remaining Documented Limitations |
|---|---|---|---|
| **NKE** | USD / Apparel & Footwear | 20-year columnar 3-statements + Common-Size + YoY + 4/4 reconciled checks; Automatic Insights (5); DuPont 3-step & 5-step (`22.1%` ROE, `1.24x`, `2.67x`, `0.80x`, `1.03x`, `0.0000 (Reconciled)`); Base/Bull/Bear forecasts; DCF + Comps; Phase 7 Forensics; Phase 8 NLP; Formatted 15-section Research Report (`0` `<pre>` dumps). | Phase 8 FinBERT `unavailable_dependency`; 100-row human validation `pending_human_annotation`. |
| **ADS.DE** | EUR / European Apparel | Prominent `PROVISIONAL_UNADJUSTED_IFRS16` caveat banner across Overview, Valuation, and Thesis; Base/Bull/Bear 3-statement forecasts cleanly split (5 IS, 6 BS, 5 CF rows) in `€`; Assumption Register reconciled (`Discount Rate (wacc)` & `Forecast Revenue Growth` show `In Valuation: YES` + `Affected Fields`). | Provisional DCF pending full IFRS 16 lease-note disclosures; ticker not in Phase 7/8/9 panels. |
| **MSFT** | USD / Technology | 7-year historical 3-statements + reconciliations; Base/Bull/Bear forecasts cleanly split; DCF valuation; Phase 7 Forensics & Phase 8 NLP. | Not in Phase 8 human-annotated validation subset (FinBERT unavailable). |
| **HINDUNILVR.NS** | INR / Consumer Staples | `₹` INR formatting across Overview, 3-statements, and Base/Bull/Bear forecasts; Provisional valuation caveat banner surfaced. | Ticker not in Phase 7/8/9 panels; provisional valuation caveats. |
| **JPM** | USD / Banking | Banking-specific Income & Credit (`NII`, `Provisions`, `Net Income Common`) & Balance Sheet (`Loans`, `Deposits`, `Common Equity`, `TCE`); Banking NIM (`2.26%`) & Provision/Loans (`0.97%`) insights; Residual Income notice in Forecasts; 5-year Residual Income Valuation & Schedule (`$264.25/sh` vs `$310.53`). | Industrial FCFF/Beneish/Altman/Sloan excluded by design for banking archetype; not in Phase 8/9 panels. |

---

## 3. Multi-Page Institutional PDF Report Verification (`src/api/report_pdf.py`)
Generated and visually inspected 8-page institutional PDFs for all 5 mandatory validation companies:
- `NKE_report.pdf` (83,678 bytes) — Cover, Executive Summary, Thesis Pillars, Geographic/Segment Bar Chart, Peer Matrix, Catalysts & Risks, Financial Overview + DuPont, Forecasts & DCF, Football Field + Comps + Scenarios, Forensics + Filings/NLP + Reconciled Assumptions.
- `MSFT_report.pdf` (80,242 bytes) — 8-page institutional report with Technology operating metrics and segment limitation notice.
- `HINDUNILVR.NS_report.pdf` (81,669 bytes) — 8-page INR (`Rs.`) report with provisional valuation disclosure.
- `JPM_report.pdf` (76,692 bytes) — 8-page Banking report with NII/Provisions/NIM/Loans-to-Deposits, 5-year Residual Income schedule, and banking forensic exclusion notice.
- `ADS.DE_report.pdf` (83,615 bytes) — 8-page EUR (`EUR`) report with `PROVISIONAL_UNADJUSTED_IFRS16` cover & DCF disclosures and Method A Diagnostic comparison.
