# Phase 11 — Frontend Handover & Integration Guide

## 1. Intended User Workflow
1. User enters a ticker (e.g., `NKE`, `MSFT`, `HINDUNILVR.NS`, `JPM`, `ADS.DE`).
2. Backend resolves company metadata (`config/integrated_research.yaml` / `config/<SLUG>.yaml`).
3. Backend loads cached Phase 1–9 outputs or triggers `build_integrated_research(ticker)` asynchronously.
4. Frontend reads `data/processed/integrated_research/<SLUG>/research_report.json` and associated CSV/JSON registries.
5. User navigates structured sections, lineage graphs, evidence monitors, and downloads `research_report.md` / `research_report.pdf`.

## 2. Dashboard Data Mapping

| Dashboard View | Primary Backend Source |
|---|---|
| Company Overview & Quality Gate | `company_snapshot.json`, `validation_report.json` |
| Historical Financials & Ratios | `data/processed/<slug>/canonical_annual_history.csv`, `performance_summary.csv` (or `jpm_banking_history.csv` / `banking_performance.csv`) |
| Forecasts & Scenarios | `data/processed/<slug>/forecasting/` (or `forecast_base_*.csv`), `scenario_analysis.json` |
| DCF / Residual Income & Comps | `valuation_bridge.json`, `data/processed/<slug>/valuation/` (or `dcf_*.csv`, `comps_*.csv`) |
| Macro Dashboard | `macro_driver_map.json`, `data/raw/macro/` |
| Forensic Accounting | `data/processed/forensics/universe/forensic_panel.csv` |
| Filing & NLP Intelligence | `data/processed/text_intelligence/` (`sentiment_company_timeline.csv`, `guidance_timeline.csv`, `risk_factor_changes.csv`, `claim_outcome_validation.csv`) |
| Market Efficiency & Backtesting | `data/processed/backtesting/` (`efficiency_tests.csv`, `signal_validation.csv`, `strategy_comparison.csv`) |
| Investment Thesis & Evidence Monitor | `thesis_propositions.json`, `investment_thesis.json`, `evidence_registry.csv`, `evidence_monitor.json`, `thesis_history.json` |
| Assumption Register & Lineage | `assumption_register.csv`, `assumption_lineage.json` |
| Integrated Report | `research_report.json`, `research_report.md`, `research_report.pdf` |

## 3. Frontend Integration Recommendations
- **Load Directly (Fast JSON):** `research_report.json`, `company_snapshot.json`, `macro_driver_map.json`, `scenario_analysis.json`, `valuation_bridge.json`, `thesis_propositions.json`, `investment_thesis.json`, `evidence_monitor.json`, `validation_report.json`.
- **Transform for UI:** Convert `assumption_lineage.json` (`edges[]`) into a DAG visualization; paginate/filter `assumption_register.csv` and `evidence_registry.csv`.
- **Async / Cached Operations:** `build_integrated_research(ticker)` (especially PDF rendering) and upstream Phase 7/8/9 batch pipelines should run as background jobs with `execution_manifest.json` polling; pre-generated company bundles should be cached.
- **UI Disclosure Rules:** Render `data_quality_gate` badges (`available_validated`, `available_with_caveats`, `missing`, `not_applicable`), display `FACT` / `MANAGEMENT GUIDANCE` / `MODEL ESTIMATE` / `ANALYST JUDGMENT` chips, and prominently flag provisional valuations (`ADS.DE`, `HINDUNILVR.NS`) and Phase 8/9 caveats.

## 4. Phase 11 Readiness Checklist
- [x] Backend frozen (`Phases 1–10`, **118/118** tests passing).
- [x] Authoritative JSON/CSV contracts documented (`docs/BACKEND_API_AND_DATA_CONTRACTS.md`).
- [x] All 5 regression archetypes verified (`NKE`, `MSFT`, `HINDUNILVR.NS`, `JPM`, `ADS.DE`).
- [x] Zero frontend code started; ready for Phase 11 UI/UX architecture.
