# Equity Research Report: Hindustan Unilever Limited (HINDUNILVR.NS)

## 1. Cover & Company Overview
- **[FACT] Ticker / Exchange:** HINDUNILVR.NS / NSE
- **[FACT] Reporting Currency / Accounting:** INR / ind_as_116
- **[FACT] Archetype / Sector:** consumer_staples_fmcg / consumer_staples_fmcg
- **[FACT] Valuation Date / Report Generated:** 2026-11-20 / 2026-12-04T12:03:04Z
- **[FACT] Market Price:** 2,052.50 INR (as of 2026-11-20, source: HINDUNILVR.NS_20261204.csv)

### Data Completeness Gate
| Module | Status | Rows | Notes |
|---|---|---:|---|
| historical_financials | available_validated | 4 | Sourced from Phase 1-6 canonical history or Phase 7 canonical panel. |
| financial_forecasts | missing | 0 | No standalone forecast CSV found. |
| valuation_outputs | available_with_caveats | 4 | Provisional DCF pending full lease-note disclosures. |
| forensic_accounting | missing | 0 | Phase 7 forensic panel. |
| nlp_filing_intelligence | missing | 0 | Ticker not in Phase 8 12-company subset. |
| market_efficiency_backtest | missing | 0 | Ticker not in Phase 9 37-company panel. |

## 2. Executive Summary
- **[ANALYST JUDGMENT] Conclusion:** **Insufficient evidence**
- **Rationale:** Base dcf_fcff_and_comps implies -53.9% vs market price, but valuation is provisional (Provisional DCF pending full lease-note disclosures.).
- **[MODEL ESTIMATE] Base Intrinsic Value / Market Price:** 946.80 INR vs 2,052.50 INR (-53.9%)
- **Evidence Balance:** 1 supporting vs 2 contradicting items

## 3. Business Model & Industry Overview
- **[FACT] Valuation Framework:** dcf_fcff_and_comps
- **[FACT] Peer Universe:** NESTLEIND.NS, BRITANNIA.NS, ITC.NS, GODREJCP.NS, PG, CL, NESN.SW

## 4. Macroeconomic Transmission & Outlook
| Macro Driver | Latest Value | Label | Operating Driver | Transmission |
|---|---:|---|---|---|
| US Consumer Price Index (Headline) (CPIAUCSL) | 337.48 index | FACT / ANALYST JUDGMENT | Gross Margin & Operating Expense Growth | Drives input-cost inflation (COGS/SG&A) and tests consumer pricing power. |
| WTI Crude Oil Price (DCOILWTICO) | 89.53 USD/bbl | FACT / ANALYST JUDGMENT | COGS & Gross Margin | Impacts freight, logistics, packaging, and petrochemical input costs. |
| India 10-Year Government Bond Yield (INDIRLTLT01STM) | 7.38 % | FACT / ANALYST JUDGMENT | INR WACC & Discount Rate | Sets local INR risk-free rate in WACC and reflects domestic monetary conditions. |
| INR / USD Exchange Rate (DEXINUS) | 92.91 INR per USD | FACT / ANALYST JUDGMENT | Gross Margin (Input Cost) | Affects imported raw material costs (palm oil, packaging) in INR. |

## 5. Historical Financial Performance [FACT]
| Fiscal Year | Revenue | Operating Income | Net Income |
|---|---:|---:|---:|
| 2023 | 595,490.00 | 130,100.00 | 101,430.00 |
| 2024 | 609,660.00 | 134,470.00 | 102,820.00 |
| 2025 | 605,730.00 | 134,530.00 | 106,800.00 |
| 2026 | 637,630.00 | 137,210.00 | 106,520.00 |

## 6. Financial Forecasts [MODEL ESTIMATE]
- _No standalone forecast table available for this ticker._

## 7. Forensic Accounting & Financial Credibility [MODEL ESTIMATE]
- _Phase 7 forensic panel._

## 8. Management & Filing Intelligence [MANAGEMENT GUIDANCE / FACT]
- _Not covered in Phase 8 12-company SEC text corpus._
- Limitation: FinBERT unavailable_dependency in current Python 3.14 environment.
- Limitation: 100-observation human validation dataset remains pending_human_annotation.

## 9. Valuation & Scenario Bridge [MODEL ESTIMATE]
- **Bear / Base / Bull (INR/sh):** 613.81 / 946.80 / 1,259.73
- **Reconciliation:** DCF / Residual Income and Comparable Multiples are reported separately without mechanical averaging.

## 10. Integrated Investment Thesis Propositions
### TH-QUALITY: Business Quality (Low — neutral_or_inconclusive)
- **Claim:** Hindustan Unilever Limited (HINDUNILVR.NS) operates a consumer_staples_fmcg model under ind_as_116.
### TH-GROWTH: Growth (Medium-High — supported_by_available_evidence)
- **Claim:** Revenue trajectory reflects consumer_staples_fmcg demand and reinvestment.
- **Supporting:** [FACT] YoY revenue growth = +5.27%
### TH-PROFITABILITY: Profitability (Medium — challenged_by_available_evidence)
- **Claim:** Operating margins depend on pricing power, mix, and cost discipline.
- **Contradicting:** [FACT] Operating margin delta = -0.69%
### TH-HEALTH: Financial Health (Insufficient Evidence — inconclusive_missing_data)
- **Claim:** Balance sheet, cash conversion, and forensic quality indicators remain intact.
### TH-VALUATION: Valuation (Medium — challenged_by_available_evidence)
- **Claim:** Intrinsic value assessed via dcf_fcff_and_comps relative to market price.
- **Contradicting:** [MODEL ESTIMATE] Base intrinsic value implies -53.9% downside vs market price.
### TH-RISK: Risk (Low — neutral_or_inconclusive)
- **Claim:** Macro, competitive, execution, and disclosure risks could impair intrinsic value.

## 11. Assumption Register Summary
- Total assumptions: 7 | By class: {'ANALYST JUDGMENT': 4, 'MODEL ESTIMATE': 2, 'FACT': 1} | Validation: PASS

## 12. Evidence Monitor
- Thesis Version: v1 (initial_baseline) | Items: 2 (Supporting: 1, Contradicting: 1, Neutral: 0, Requires Review: 0)

## 13. Risk Assessment
- Macro, competitive, disclosure, and model-uncertainty risks are tracked in `TH-RISK` and `evidence_registry.csv`.

## 14. Investment Conclusion [ANALYST JUDGMENT]
- **Insufficient evidence:** Base dcf_fcff_and_comps implies -53.9% vs market price, but valuation is provisional (Provisional DCF pending full lease-note disclosures.).

## 15. Sources, Epistemic Taxonomy & Limitations
- Epistemic labels strictly distinguish `FACT`, `MANAGEMENT GUIDANCE`, `EXTERNAL ESTIMATE`, `MODEL ESTIMATE`, and `ANALYST JUDGMENT`.