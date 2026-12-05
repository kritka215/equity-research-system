# Equity Research Report: NIKE, Inc. (NKE)

## 1. Cover & Company Overview
- **[FACT] Ticker / Exchange:** NKE / NYSE
- **[FACT] Reporting Currency / Accounting:** USD / us_gaap
- **[FACT] Archetype / Sector:** consumer_retail / Consumer Discretionary & Retail
- **[FACT] Valuation Date / Report Generated:** 2026-11-20 / 2026-12-04T12:02:48Z
- **[FACT] Market Price:** 32.92 USD (as of 2026-11-20, source: NKE_20261125.csv)

### Data Completeness Gate
| Module | Status | Rows | Notes |
|---|---|---:|---|
| historical_financials | available_validated | 20 | Sourced from Phase 1-6 canonical history or Phase 7 canonical panel. |
| financial_forecasts | available_validated | 5 | Phase 2/5/6 base forecast income statement. |
| valuation_outputs | available_validated | 1 | Using dcf_fcff_and_comps. |
| forensic_accounting | available_validated | 8 | Phase 7 forensic panel. |
| nlp_filing_intelligence | available_with_caveats | 20 | FinBERT unavailable_dependency; 100-row human validation pending_human_annotation. |
| market_efficiency_backtest | available_with_caveats | 16 | Conditional on 2026 surviving 37-company universe. |

## 2. Executive Summary
- **[ANALYST JUDGMENT] Conclusion:** **Potentially attractive but requiring further evidence**
- **Rationale:** Base valuation implies +41.7% upside, but 4 contradicting evidence items require resolution.
- **[MODEL ESTIMATE] Base Intrinsic Value / Market Price:** 46.63 USD vs 32.92 USD (+41.7%)
- **Evidence Balance:** 1 supporting vs 4 contradicting items

## 3. Business Model & Industry Overview
- **[FACT] Valuation Framework:** dcf_fcff_and_comps
- **[FACT] Peer Universe:** LULU, DECK, COLM, UAA, VFC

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
| 2022 | 46,710.00 | 6,675.00 | 6,046.00 |
| 2023 | 51,217.00 | 5,915.00 | 5,070.00 |
| 2024 | 51,362.00 | 6,311.00 | 5,700.00 |
| 2025 | 46,309.00 | 3,702.00 | 3,219.00 |
| 2026 | 46,398.00 | 3,797.00 | 3,108.00 |

## 6. Financial Forecasts [MODEL ESTIMATE]
- Forecast income rows available: 5

## 7. Forensic Accounting & Financial Credibility [MODEL ESTIMATE]
- FY2026: Beneish M-Score = -2.19 (below_threshold), Sloan Accrual = 0.01, Piotroski F-Score = 5.0/9, Altman Zone = safe.

## 8. Management & Filing Intelligence [MANAGEMENT GUIDANCE / FACT]
- Filings parsed: 8/8; Guidance items: 119; YoY New Risks: 11; Claims: 12.
- Limitation: FinBERT unavailable_dependency in current Python 3.14 environment.
- Limitation: 100-observation human validation dataset remains pending_human_annotation.

## 9. Valuation & Scenario Bridge [MODEL ESTIMATE]
- **Bear / Base / Bull (USD/sh):** 37.27 / 46.63 / 54.85
- **Reconciliation:** DCF / Residual Income and Comparable Multiples are reported separately without mechanical averaging.

## 10. Integrated Investment Thesis Propositions
### TH-QUALITY: Business Quality (Low — neutral_or_inconclusive)
- **Claim:** NIKE, Inc. (NKE) operates a consumer_retail model under us_gaap.
### TH-GROWTH: Growth (Low — neutral_or_inconclusive)
- **Claim:** Revenue trajectory reflects Consumer Discretionary & Retail demand and reinvestment.
### TH-PROFITABILITY: Profitability (Low — neutral_or_inconclusive)
- **Claim:** Operating margins depend on pricing power, mix, and cost discipline.
### TH-HEALTH: Financial Health (Low — neutral_or_inconclusive)
- **Claim:** Balance sheet, cash conversion, and forensic quality indicators remain intact.
### TH-VALUATION: Valuation (Medium-High — supported_by_available_evidence)
- **Claim:** Intrinsic value assessed via dcf_fcff_and_comps relative to market price.
- **Supporting:** [MODEL ESTIMATE] Base intrinsic value implies +41.7% upside vs market price.
### TH-RISK: Risk (Medium — challenged_by_available_evidence)
- **Claim:** Macro, competitive, execution, and disclosure risks could impair intrinsic value.
- **Contradicting:** [FACT] New YoY risk in supply_chain_manufacturing; [FACT] New YoY risk in geopolitical_trade; [FACT] New YoY risk in supply_chain_manufacturing

## 11. Assumption Register Summary
- Total assumptions: 11 | By class: {'ANALYST JUDGMENT': 5, 'MANAGEMENT GUIDANCE': 3, 'MODEL ESTIMATE': 2, 'FACT': 1} | Validation: PASS

## 12. Evidence Monitor
- Thesis Version: v1 (initial_baseline) | Items: 15 (Supporting: 0, Contradicting: 4, Neutral: 4, Requires Review: 7)

## 13. Risk Assessment
- Macro, competitive, disclosure, and model-uncertainty risks are tracked in `TH-RISK` and `evidence_registry.csv`.

## 14. Investment Conclusion [ANALYST JUDGMENT]
- **Potentially attractive but requiring further evidence:** Base valuation implies +41.7% upside, but 4 contradicting evidence items require resolution.

## 15. Sources, Epistemic Taxonomy & Limitations
- Epistemic labels strictly distinguish `FACT`, `MANAGEMENT GUIDANCE`, `EXTERNAL ESTIMATE`, `MODEL ESTIMATE`, and `ANALYST JUDGMENT`.