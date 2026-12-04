# Phase 11 — Product Architecture & Design Specification (`PHASE_11_PRODUCT_SPECIFICATION.md`)

**Date:** 2026-12-04  
**Branch:** `frontend`

---

## 1. Design Philosophy: Institutional Research Workstation
- **Visual System:** Clean, high-contrast institutional light/slate research workstation aesthetic (`#f8fafc` canvas, `#ffffff` elevated surfaces, `#0f172a` primary typography, `#1e40af` / `#0f766e` / `#b45309` / `#be123c` semantic accents, crisp `1px` `#e2e8f0` hairlines, tabular numerals `tabular-nums`, generous whitespace, responsive layout).
- **Information Hierarchy:** Progressive disclosure — lead with executive conclusions, key financial developments, and provisional caveats; provide full 3-statement tables, common-size/YoY views, reconciliations, and supporting evidence on demand.
- **No Fake Data:** Every figure, chart, reconciliation, and insight traces directly to backend JSON/CSV outputs; unavailable modules (e.g., Phase 8 NLP for non-SEC tickers `HINDUNILVR.NS`, `JPM`, `ADS.DE`) explicitly state coverage boundaries.

---

## 2. Primary Analyst Workflow Navigation (10 Modules)

1. **Research Overview (`overview`)**: Executive briefing answering what the company does, revenue/margin trajectory, key strengths & weaknesses, major risks & provisional valuation caveats, recent filings/evidence, and what an analyst should investigate next.
2. **Financial Statements (`financials`)**: Conventional 3-statement presentation (`Income Statement`, `Balance Sheet`, `Cash Flow Statement`) with:
   - Standard View (`$M` / `₹M` / `€M`), **Common-Size View** (`% of Revenue` / `% of Total Assets`), and **YoY Change View** (`%` / `bps`)
   - Reported vs. Derived distinction, Latest FY highlighting, search/filter
   - **Automated 3-Statement Reconciliation Panel** (Assets = Liabilities + Equity, Net Income -> CFO link, CapEx -> Investing CF, Ending Cash vs. Balance Sheet Cash) flagging any discrepancy honestly
   - Banking-specific statements (`NII`, `Provisions`, `Loans`, `Deposits`, `Common Equity`, `CET1`) for `JPM`
3. **Financial Analysis (`analysis`)**:
   - **Automatic Financial Insight Engine** producing structured insights (Headline, Materiality/Severity, Numerical Evidence, Historical Comparison, Financial Significance, Possible Explanations [explicitly labelled as hypotheses], Next Investigation Steps, Source References)
   - Dedicated analytical tabs: **Growth & Expense Structure**, **Profitability & Returns**, **Liquidity & Leverage**, **Working Capital & Efficiency**, **Cash Flow Quality**, and **DuPont Decomposition (3-Step & 5-Step)** with explicit formulas, numerators, denominators, units, and reconciliation error check
   - Purposeful large analytical charts paired with explanatory takeaways
4. **Industry & Peers (`industry`)**: Peer selection rationale, comparability caveats (accounting standards / currency / business model), and peer benchmarking tables (industrial vs. banking).
5. **Forecast Model (`forecasts`)**: Integrated 3-statement forward model (`Income Statement`, `Balance Sheet`, `Cash Flow`, `FCFF` where available) across `Base`, `Bull`, and `Bear` scenarios, clearly separated from Historical Actuals, plus an explicit **Forecast Driver & Assumption Traceability** view.
6. **Filings & NLP (`filings`)**: Management commentary, guidance vs. actual claim validation, risk factor evolution (`added` / `removed` / `repeated`), sentiment timeline, and honest coverage disclosure (e.g., FinBERT unavailable / non-SEC subset).
7. **Forensic Analysis (`forensics`)**: Beneish M-Score, Sloan Accruals, Piotroski F-Score, Altman Z-Score with metric definitions, trigger explanations, limitations, and banking exclusion notice for `JPM`.
8. **Valuation (`valuation`)**: DCF / Residual Income Valuation Bridge, Scenario Comparison, Comparable Multiples, Sensitivity Matrix, **Provisional Valuation & IFRS 16 Caveat Banner**, and **Reconciled Assumption Register** (`FACT`, `MODEL ESTIMATE`, `ANALYST JUDGMENT`, `valuation_incorporated`, `affected_model_fields`).
9. **Investment Thesis (`thesis`)**: Evidence-backed thesis pillars with supporting/contradicting/neutral evidence, invalidation conditions, and version history.
10. **Research Report (`report`)**: Publication-grade formatted equity research report with print & PDF export.
