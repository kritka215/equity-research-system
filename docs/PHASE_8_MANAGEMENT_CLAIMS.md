# Phase 8 — Management Claims & Financial Outcome Validation

## 1. Claim Extraction (`erp_core/text_intelligence/management_claims.py`)
- Extracts forward-looking strategic claims from MD&A (`Item 7`, `Part I Item 2`) across 6 categories:
  - `margin_expansion`, `revenue_growth`, `capex_investment`, `cost_efficiency`, `working_capital_inventory`, `demand_outlook`.
- Infers `expected_direction` (`up`, `down`, `neutral`).

## 2. Outcome Validation (`erp_core/text_intelligence/claim_validation.py`)
- Links each claim to Phases 1–7 `data/processed/forensics/universe/raw_canonical_panel.csv` using strictly subsequent fiscal periods (`outcome_period_end > claim.period_end`).
- Evaluates realized changes in `operating_margin` (or `gross_margin` fallback), `revenue`, `capex`, or `inventory_to_revenue` / `cfo_margin`:
  - `confirmed`, `contradicted`, `neutral`, `pending_future_period`, or `unavailable_realized_metric`.
