# Phase 8 — Risk Factor Extraction & YoY Change Intelligence

## 1. Item 1A Taxonomy (`erp_core/text_intelligence/risk_factor_extraction.py`)
- Extracts all `Item 1A` (10-K) and `Part II Item 1A` (10-Q) prose blocks.
- Classifies each risk block into 10 institutional risk themes (`ai_technology_disruption`, `cybersecurity_privacy`, `supply_chain_manufacturing`, `geopolitical_trade`, `regulatory_legal`, `macroeconomic_rates`, `competition_pricing`, `customer_concentration`, `labor_talent`, `financial_leverage_liquidity`) or `general_operational`.
- Flags `high` severity cues (`materially and adversely`, `significant adverse`, `catastrophic`, `substantial losses`).

## 2. Year-over-Year Risk Diffing (`erp_core/text_intelligence/risk_factor_changes.py`)
- Compares consecutive `10-K` filings per company using token-shingle Jaccard similarity:
  - `similarity >= 0.85` -> `unchanged`
  - `0.35 <= similarity < 0.85` -> `materially_modified`
  - `similarity < 0.35` -> `new_risk` (or `removed_risk` when an old block has no match >= 0.35 in the newer filing).
