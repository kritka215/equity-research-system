# Frontend Component Reference

- **`CompanyHeader`** (`frontend/src/components/CompanyHeader.tsx`): Displays company name, ticker, exchange, currency, accounting standard, market price & date, valuation date, valuation method, thesis conclusion badge, validation status badge, interactive **Re-run Research** button (with job polling), **Dark/Light Theme Toggle**, and amber **Provisional Valuation Caveat** banner (`ADS.DE`, `HINDUNILVR.NS`).
- **`SidebarNav`** (`frontend/src/components/SidebarNav.tsx`): 11 analytical tabs (`Overview`, `Financials`, `Forecasts`, `Valuation`, `Industry & Peers`, `Macro Intelligence`, `Forensic Accounting`, `Filings & NLP`, `Quantitative Research`, `Investment Thesis`, `Research Report`) plus quick validation case links.
- **`DataTable`** (`frontend/src/components/DataTable.tsx`): Generic client-side sortable/filterable table with `tabular-nums` right-aligned numeric columns and clean empty states.
- **`Badges`** (`frontend/src/components/Badges.tsx`):
  - `EpistemicBadge`: Color-coded chips for `FACT`, `MANAGEMENT GUIDANCE`, `MODEL ESTIMATE`, and `ANALYST JUDGMENT`.
  - `StatusBadge`: Semantic status chips (`available_validated`, `available_with_caveats`, `supporting`, `contradicting`, `not_applicable`, `exploratory`, `not_supported`).
  - `ConclusionBadge`: Styled thesis conclusions (`Attractive`, `Potentially attractive...`, `Fairly valued`, `Unattractive`, `Insufficient evidence`).
- **View Modules (`frontend/src/components/views/`):**
  - `OverviewView`, `FinancialsView`, `ForecastsView`
  - `ValuationView`, `IndustryView`, `MacroView` (with interactive Discount-Rate Shock Simulator)
  - `ForensicsView`, `FilingsNlpView`, `QuantResearchView`
  - `ThesisView`, `ResearchReportView`
