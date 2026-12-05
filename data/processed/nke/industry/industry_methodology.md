# PHASE 4 — INDUSTRY INTELLIGENCE METHODOLOGY

**As-Of Date:** 2026-11-20  
**Architecture:** Reusable engines in `erp_core/peer_benchmarking.py`, `erp_core/industry_metrics.py`, `erp_core/forecast_bridge.py`; Stage 2 normalized layer in `src/industry/normalize_industry_data.py`; Stage 3 orchestration in `src/industry/build_industry_intelligence.py`.

1. **Currency & FX:** Flow metrics translated at fiscal-period arithmetic mean (`DEXUSEU` multiply for EUR; `1/DEXSZUS` multiply for CHF); balance-sheet stocks translated at fiscal period-end FX.
2. **Accounting Basis:** US GAAP ASC 842 vs IFRS 16 preserved separately. `ONON` lease-adjusted EBITDA (`EBITDA - lease_payments`) is explicitly a proxy, not a definitive US GAAP equivalent. `ADS.DE`/`PUM.DE` lease outflows are unavailable and left `NaN`.
3. **Missing Data:** Missing XBRL tags and unverified 10-K sub-segments remain `unavailable` (`NaN`), never zero-filled.
4. **Segment Separation:** Product, Geography, and Channel are never summed across dimensions; differences vs consolidated revenue are reported neutrally as `unreconciled_difference`.
5. **Non-Destructive Bridge:** `forecast_bridge.csv` validates against Phase 2 `forecast_assumptions.csv` read-only and defaults to `PENDING_ANALYST_REVIEW`.
