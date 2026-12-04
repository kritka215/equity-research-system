# Institutional Equity Research Report Specification (`RESEARCH_REPORT_SPECIFICATION.md`)

**Benchmark:** 14-Page Elphinstone Research Group Nike Equity Research Report  
**Generator:** `src/api/report_pdf.py` (served via `/api/company/{ticker}/pdf`) + mirrored in-app by `EquityReportView`

## Mandatory Report Sections
- **Cover Page:** Company Name, Ticker & Exchange, Sector/Archetype, Report Date, Current Price, Target Price, Recommendation, Risk Rating, Configurable Research Attribution, Academic/Educational Disclosure.
- **Page Header & Footer:** Running section title, Research Attribution, Page Number (`Page X of N`).
- **Table of Contents**
1. **Executive Summary** (Company brief, investment situation, valuation summary, target price, upside, recommendation, key positives/negatives)
2. **Investment Thesis** (Core thesis, bullish/bearish arguments, debates, catalysts, risks, invalidation conditions)
3. **Company Overview** (Background, business model, segment/geographic revenue & charts where disclosed, supply chain)
4. **Industry Overview** (Industry structure, macro drivers, regulatory/tech factors)
5. **Market Trends & Total Addressable Market** (Growth, TAM/share status with external source dates)
6. **Competitive Landscape & Strategic Positioning** (Peer group, comparison table, market share chart, advantages/weaknesses)
7. **Catalysts & Risks** (Company-specific & industry catalysts and risks with financial transmission)
8. **Operating / Sector Analysis** (Consumer/brand/inventory for Retail; R&D/CapEx for Tech; Loan/Deposit/NIM/Credit for Banking)
9. **Financial Overview** (Summary Income, Balance Sheet, Cash Flow, Growth, Margins, Liquidity, Leverage, Efficiency, DuPont + Revenue/Margin chart)
10. **Forecasts & Operating Assumptions** (Historical vs. projected table, Revenue/Margin/FCF chart, key drivers)
11. **Discounted Cash Flow / Residual Income Analysis** (WACC/Ke buildup, FCFF or RI schedule, Terminal Value, EV-to-Equity bridge, Sensitivity)
12. **Valuation Summary** (DCF/RI vs. Comps reconciliation, Football Field / Scenario chart, Target Price, Conclusion)
13. **Public Company Comparables** (Peer multiples & financial comparison, premium/discount rationale)
14. **Investment Scenarios** (Bear, Base, Bull assumptions, financial consequences, implied prices)
15. **Forensic Accounting & Financial Quality** (Beneish M, Sloan Accruals, Piotroski F, Altman Z, limitations, banking exclusion)
16. **Filings & Qualitative Research** (Filing developments, risk changes, guidance, claims, FinBERT/subset limitations)
17. **Key Assumptions & Research Limitations** (Fact vs. Model Estimate vs. Analyst Judgment register, provisional caveats)
18. **Disclosures & Sources** (Data sources, filing references, market-data dates, valuation date, educational/research disclosure)
