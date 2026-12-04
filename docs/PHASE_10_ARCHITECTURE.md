# Phase 10 — Integrated Investment Thesis & Reporting Architecture

## 1. Purpose & Flow
Phase 10 integrates frozen Phases 1–9 into a single-ticker research orchestrator that traces:
`Macroeconomic Driver -> Transmission Mechanism -> Company Exposure -> Operating Driver -> Assumption Register & Lineage -> Forecast & Valuation Bridge -> Structured Thesis Propositions -> Evidence Monitor -> JSON / CSV / Markdown / PDF Report`.

## 2. Package Structure
- **Config:** `config/integrated_research.yaml` (company aliases, archetype-filtered FRED macro drivers, scenario definitions, output flags).
- **Core Package (`erp_core/integrated_research/`):**
  - `common.py`: Config loader, epistemic taxonomy (`FACT`, `MANAGEMENT GUIDANCE`, `EXTERNAL ESTIMATE`, `MODEL ESTIMATE`, `ANALYST JUDGMENT`), deterministic IDs.
  - `orchestration.py`: `build_research_context(ticker)` resolves company metadata, routes industrial DCF/Comps vs banking Residual Income, runs the Data-Quality Gate, and builds `company_snapshot.json`.
  - `macro_transmission.py`: `build_macro_driver_map(ctx)` attaches only archetype-applicable FRED series from `data/raw/macro/` and builds 7-link transmission chains.
  - `assumption_register.py`: `build_assumption_register(ctx, macro_map)` builds `assumption_register.csv`, `assumption_lineage.json` (directed graph), and runs consistency checks (`validate_assumptions`).
  - `scenario_valuation.py`: `build_scenario_and_valuation_bridge(ctx, macro_map, asm_df)` reconciles Base/Bull/Bear valuations from Phases 1–6 without duplicating valuation engines.
  - `evidence_monitor.py`: `build_evidence_registry(ctx)` and `evaluate_evidence_and_update_history()` preserve immutable `thesis_history.json` versions.
  - `thesis_engine.py`: `build_investment_thesis()` builds 6 structured thesis propositions (`TH-QUALITY`, `TH-GROWTH`, `TH-PROFITABILITY`, `TH-HEALTH`, `TH-VALUATION`, `TH-RISK`) and a reasoned conclusion (`Attractive`, `Potentially attractive but requiring further evidence`, `Fairly valued`, `Unattractive`, `Insufficient evidence`).
  - `report_builder.py`: `assemble_report_json()`, `render_markdown_from_json()`, `render_pdf_from_markdown()` (`matplotlib` `PdfPages`), and `validate_report_outputs()`.
- **Pipeline (`src/integrated_research/`):** `build_integrated_research.py` (`--ticker <TICKER>`), writing both latest views under `data/processed/integrated_research/<SLUG>/` and immutable timestamped snapshots under `history/run_<UTC>/`.
