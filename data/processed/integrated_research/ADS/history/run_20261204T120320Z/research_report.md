# Equity Research Report: adidas AG (ADS.DE)

## 1. Cover & Company Overview
- **[FACT] Ticker / Exchange:** ADS.DE / XETRA
- **[FACT] Reporting Currency / Accounting:** EUR / ifrs_16
- **[FACT] Archetype / Sector:** consumer_retail / General
- **[FACT] Valuation Date / Report Generated:** 2026-11-20 / 2026-12-04T12:03:20Z
- **[FACT] Market Price:** 165.00 EUR (as of 2026-11-20, source: ADS.DE_20261204.csv)

### Data Completeness Gate
| Module | Status | Rows | Notes |
|---|---|---:|---|
| historical_financials | available_validated | 4 | Sourced from Phase 1-6 canonical history or Phase 7 canonical panel. |
| financial_forecasts | missing | 0 | No standalone forecast CSV found. |
| valuation_outputs | available_with_caveats | 6 | Provisional DCF pending full lease-note disclosures. |
| forensic_accounting | missing | 0 | Phase 7 forensic panel. |
| nlp_filing_intelligence | missing | 0 | Ticker not in Phase 8 12-company subset. |
| market_efficiency_backtest | missing | 0 | Ticker not in Phase 9 37-company panel. |

## 2. Executive Summary
- **[ANALYST JUDGMENT] Conclusion:** **Potentially attractive but requiring further evidence**
- **Rationale:** Base dcf_fcff_and_comps implies +82.7% vs market price, but valuation is provisional (Provisional DCF pending full lease-note disclosures.).
- **[MODEL ESTIMATE] Base Intrinsic Value / Market Price:** 301.46 EUR vs 165.00 EUR (+82.7%)
- **Evidence Balance:** 3 supporting vs 0 contradicting items

## 3. Business Model & Industry Overview
- **[FACT] Valuation Framework:** dcf_fcff_and_comps
- **[FACT] Peer Universe:** NKE, PUM.DE, ONON, DECK, LULU, UAA, VFC, COLM

## 4. Macroeconomic Transmission & Outlook
| Macro Driver | Latest Value | Label | Operating Driver | Transmission |
|---|---:|---|---|---|
| US 10-Year Treasury Yield (DGS10) | 4.92 % | FACT / ANALYST JUDGMENT | WACC / Cost of Equity & Interest Expense | Changes equity discount rate (risk-free rate in WACC) and corporate borrowing costs; for banks affects net interest margin and securities portfolio duration. |
| US Consumer Price Index (Headline) (CPIAUCSL) | 337.48 index | FACT / ANALYST JUDGMENT | Gross Margin & Operating Expense Growth | Drives input-cost inflation (COGS/SG&A) and tests consumer pricing power. |
| US Retail & Food Services Sales (RSAFS) | 748,220.00 USD_M | FACT / ANALYST JUDGMENT | Revenue Growth | Reflects aggregate consumer discretionary spending demand. |
| WTI Crude Oil Price (DCOILWTICO) | 89.53 USD/bbl | FACT / ANALYST JUDGMENT | COGS & Gross Margin | Impacts freight, logistics, packaging, and petrochemical input costs. |
| USD / EUR Exchange Rate (DEXUSEU) | 1.09 USD per EUR | FACT / ANALYST JUDGMENT | Reported Revenue Growth & Gross Margin | Translates EUR-denominated revenues and costs into USD (or vice versa). |

## 5. Historical Financial Performance [FACT]
| Fiscal Year | Revenue | Operating Income | Net Income |
|---|---:|---:|---:|
| 2022 | 22,511.00 | 729.00 | 612.00 |
| 2023 | 21,427.00 | 279.00 | -75.00 |
| 2024 | 23,683.00 | 1,337.00 | 764.00 |
| 2025 | 24,811.00 | 2,056.00 | 1,340.00 |

## 6. Financial Forecasts [MODEL ESTIMATE]
- _No standalone forecast table available for this ticker._

## 7. Forensic Accounting & Financial Credibility [MODEL ESTIMATE]
- _Phase 7 forensic panel._

## 8. Management & Filing Intelligence [MANAGEMENT GUIDANCE / FACT]
- _Not covered in Phase 8 12-company SEC text corpus._
- Limitation: FinBERT unavailable_dependency in current Python 3.14 environment.
- Limitation: 100-observation human validation dataset remains pending_human_annotation.

## 9. Valuation & Scenario Bridge [MODEL ESTIMATE]
- **Bear / Base / Bull (EUR/sh):** 151.18 / 301.46 / 472.81
- **Reconciliation:** DCF / Residual Income and Comparable Multiples are reported separately without mechanical averaging.

## 10. Integrated Investment Thesis Propositions
### TH-QUALITY: Business Quality (Low — neutral_or_inconclusive)
- **Claim:** adidas AG (ADS.DE) operates a consumer_retail model under ifrs_16.
### TH-GROWTH: Growth (Medium-High — supported_by_available_evidence)
- **Claim:** Revenue trajectory reflects General demand and reinvestment.
- **Supporting:** [FACT] YoY revenue growth = +4.76%
### TH-PROFITABILITY: Profitability (Medium-High — supported_by_available_evidence)
- **Claim:** Operating margins depend on pricing power, mix, and cost discipline.
- **Supporting:** [FACT] Operating margin delta = +2.64%
### TH-HEALTH: Financial Health (Insufficient Evidence — inconclusive_missing_data)
- **Claim:** Balance sheet, cash conversion, and forensic quality indicators remain intact.
### TH-VALUATION: Valuation (Medium-High — supported_by_available_evidence)
- **Claim:** Intrinsic value assessed via dcf_fcff_and_comps relative to market price.
- **Supporting:** [MODEL ESTIMATE] Base intrinsic value implies +82.7% upside vs market price.
### TH-RISK: Risk (Low — neutral_or_inconclusive)
- **Claim:** Macro, competitive, execution, and disclosure risks could impair intrinsic value.

## 11. Assumption Register Summary
- Total assumptions: 8 | By class: {'ANALYST JUDGMENT': 5, 'MODEL ESTIMATE': 2, 'FACT': 1} | Validation: PASS

## 12. Evidence Monitor
- Thesis Version: v1 (initial_baseline) | Items: 2 (Supporting: 2, Contradicting: 0, Neutral: 0, Requires Review: 0)

## 13. Risk Assessment
- Macro, competitive, disclosure, and model-uncertainty risks are tracked in `TH-RISK` and `evidence_registry.csv`.

## 14. Investment Conclusion [ANALYST JUDGMENT]
- **Potentially attractive but requiring further evidence:** Base dcf_fcff_and_comps implies +82.7% vs market price, but valuation is provisional (Provisional DCF pending full lease-note disclosures.).

## 15. Sources, Epistemic Taxonomy & Limitations
- Epistemic labels strictly distinguish `FACT`, `MANAGEMENT GUIDANCE`, `EXTERNAL ESTIMATE`, `MODEL ESTIMATE`, and `ANALYST JUDGMENT`.