# Phase 10 — Handover Document

## 1. Execution Instructions
Run the integrated research pipeline for any supported ticker:
```powershell
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker NKE
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker MSFT
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker HINDUNILVR.NS
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker JPM
.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker ADS.DE
```

## 2. Output Locations (`data/processed/integrated_research/<SLUG>/`)
Each run writes both the latest view and an immutable `history/run_<UTC>/` snapshot containing:
- `company_snapshot.json`, `macro_driver_map.json`
- `assumption_register.csv`, `assumption_lineage.json`
- `scenario_analysis.json`, `valuation_bridge.json`
- `thesis_propositions.json`, `investment_thesis.json`, `thesis_history.json`
- `evidence_registry.csv`, `evidence_monitor.json`
- `research_report.json`, `research_report.md`, `research_report.pdf`
- `validation_report.json`, `execution_manifest.json`

## 3. Extending to New Companies & Macro Drivers
- Add company metadata/aliases to `config/integrated_research.yaml` (`company_aliases`) or `config/forensic_universe.yaml`.
- Add FRED macro drivers and `applicable_archetypes` in `config/integrated_research.yaml` (`macro_drivers`).
