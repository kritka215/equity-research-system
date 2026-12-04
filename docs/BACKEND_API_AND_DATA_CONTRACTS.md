# Backend API & Data Contracts (Phase 11 Interface Specification)

## 1. Callable Entry Points & CLI
- **Python Callable:** `from src.integrated_research.build_integrated_research import build_integrated_research` -> `manifest = build_integrated_research(ticker: str, config_path: str | Path = "config/integrated_research.yaml") -> dict`
- **Context Builder:** `from erp_core.integrated_research.orchestration import build_research_context` -> `ResearchContext`
- **CLI Entry Point:** `.\.venv\Scripts\python.exe -m src.integrated_research.build_integrated_research --ticker <TICKER>`
- **Error Format:** Unknown tickers raise `ValueError`; missing configs raise `FileNotFoundError`. Optional missing upstream datasets do NOT raise—they are recorded in `data_quality_gate` as `missing` or `not_applicable`.

## 2. Authoritative Output Contracts (`data/processed/integrated_research/<SLUG>/`)

| Artifact | Direct Frontend Use? | Key Fields / Schema |
|---|---|---|
| `research_report.json` | **Yes (Primary)** | `metadata` (`report_version`, `ticker`, `company_name`, `currency`, `valuation_date`, `generated_at_utc`, `data_quality_gate`), `sections` (`1_cover_and_overview` through `15_sources_and_methodology`) |
| `company_snapshot.json` | **Yes** | `ticker`, `slug`, `company_name`, `exchange`, `reporting_currency`, `accounting_standard`, `archetype`, `sector`, `valuation_method`, `valuation_date`, `market_price`, `market_price_date`, `market_price_source`, `peers`, `data_quality_summary` |
| `macro_driver_map.json` | **Yes** | `ticker`, `archetype`, `currency`, `driver_count`, `drivers[]` (`macro_code`, `macro_variable`, `latest_value`, `unit`, `observation_date`, `observation_epistemic_label`, `exposure_epistemic_label`, `transmission_mechanism`, `operating_driver`, `valuation_impact`) |
| `assumption_register.csv` | **Yes (Table)** | `assumption_id`, `ticker`, `currency`, `assumption_name`, `assumption_category`, `model_variable`, `base_case_value`, `bull_case_value`, `bear_case_value`, `unit`, `effective_period`, `source_type` (`FACT`/`MANAGEMENT GUIDANCE`/`MODEL ESTIMATE`/`ANALYST JUDGMENT`), `source_reference`, `source_date`, `validation_status`, `valuation_impact` |
| `assumption_lineage.json` | **Transform for Graph UI** | `node_count`, `edge_count`, `edges[]` (`from`, `to`, `relation`) |
| `scenario_analysis.json` | **Yes** | `ticker`, `currency`, `valuation_method`, `market_price`, `scenarios.{base,bull,bear}` (`label`, `implied_value_per_share`, `source`, `epistemic_label`) |
| `valuation_bridge.json` | **Yes** | `base_implied_value`, `bull_implied_value`, `bear_implied_value`, `base_vs_market_upside_pct`, `comps_reconciliation[]`, `bridge_chain[]` |
| `thesis_propositions.json` | **Yes** | Array of 6 pillar objects (`proposition_id`, `category`, `claim`, `supporting_evidence[]`, `contradicting_evidence[]`, `neutral_evidence[]`, `confidence_level`, `status`, `last_updated`) |
| `investment_thesis.json` | **Yes** | `conclusion`, `conclusion_rationale`, `supporting_evidence_count`, `contradicting_evidence_count`, `confidence_methodology` |
| `evidence_registry.csv` | **Yes (Table)** | `evidence_id`, `ticker`, `source_type`, `source_name`, `source_reference`, `publication_date`, `period_covered`, `evidence_category`, `evidence_text`, `normalised_claim`, `related_thesis_proposition`, `evidence_direction`, `materiality`, `reliability`, `validation_status` |
| `evidence_monitor.json` | **Yes** | `total_evidence_items`, `supporting_count`, `contradicting_count`, `neutral_count`, `uncertain_requires_review_count`, `thesis_version`, `thesis_delta`, `continuous_internet_monitoring` (`false`) |
| `validation_report.json` | **Yes (Status Badge)** | `status` (`PASS`/`WARN`), `checks` (`ticker_present_in_markdown`, `currency_present_in_markdown`, `epistemic_labels_present`, `assumption_validation_status`, `valuation_bridge_matches_json`) |
| `execution_manifest.json` | **Yes (Run Metadata)** | `ticker`, `slug`, `run_id`, `history_dir`, `latest_dir`, `conclusion`, `validation_status` |

## 3. Conventions & Missing-Data Handling
- **Currencies:** Preserved in local reporting currency (`USD`, `EUR`, `INR`)—never silently converted without explicit FX metadata.
- **Dates:** ISO-8601 (`YYYY-MM-DD`) for `valuation_date`, `filing_date`, `period_end`, and UTC ISO-8601 (`YYYY-MM-DDTHH:MM:SSZ`) for `generated_at_utc`.
- **Missing / Provisional Data:** Missing numbers serialize as `null` in JSON / empty in CSV (never coerced to `0`). Provisional valuations (`ADS.DE`, `HINDUNILVR.NS`) carry `available_with_caveats` in `data_quality_gate`.
