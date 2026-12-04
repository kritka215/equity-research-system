# Phase 8 — Guidance Extraction & Revision Tracking

## 1. Extraction Rules (`erp_core/text_intelligence/guidance_extraction.py`)
- Scans MD&A (`Item 7`, `Part I Item 2`) and Business (`Item 1`) sentences for forward-looking cues (`expect`, `anticipate`, `project`, `forecast`, `guidance`, `outlook`, `target`, `estimate`, `fiscal 202x`, `next fiscal year`).
- Maps matched sentences to canonical metrics: `revenue`, `gross_margin`, `operating_margin`, `operating_income`, `eps`, `capex`, `free_cash_flow`, `tax_rate`.
- Distinguishes:
  - `quantitative_range` (`$low to $high`, `X% to Y%`) -> normalized to `USD_M`, `USD_per_share`, or `percent` with `low_value`, `high_value`, `midpoint_value`.
  - `quantitative_point` (`approximately $X`, `at least X%`) -> `point`, `floor`, or `ceiling`.
  - `qualitative` -> directional signal (`up`, `down`, `flat`, `neutral`).

## 2. Guidance Timeline (`erp_core/text_intelligence/guidance_timeline.py`)
- Orders comparable `(ticker, metric, target_horizon, unit)` records by `filing_date`.
- Classifies sequential updates as `initiated`, `raised`, `lowered`, `narrowed`, `widened`, `reiterated`, or `qualitative_update`.
