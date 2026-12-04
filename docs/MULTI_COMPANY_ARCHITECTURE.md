# Multi-Company Platform Architecture

**Principle:** `Company Configuration (config/{TICKER}.yaml) + Normalized Canonical Data (data/processed/{slug}/) + Reusable Analytical Engines (erp_core/) = Isolated Company Research Outputs`

---

## 1. Layer Separation

| Layer | Location | Responsibility |
|---|---|---|
| **Analytical Core (Company-Agnostic)** | `erp_core/` (`performance.py`, `forecast.py`, `dcf.py`, `comps.py`, `market_data.py`, `market_intel.py`, `event_study.py`, `macro.py`, `peer_benchmarking.py`, `industry_metrics.py`, `forecast_bridge.py`) | Pure financial, econometric, forecasting, and valuation math. Zero company-specific hardcoding. |
| **Company Configuration** | `config/NKE.yaml`, `config/ADS.yaml` | Ticker, slug, exchange, reporting currency (`USD` vs `EUR`), accounting standard (`us_gaap` vs `ifrs_16`), `include_leases_in_debt` flag, fiscal year-end month, benchmark (`^GSPC` vs `^GDAXI`), peer universe, WACC parameters, scenario drivers, and company events. |
| **Source-Specific Ingestion & Normalization** | `erp_core/adapters.py` (SEC EDGAR US GAAP) + `src/fundamentals/ads_normalization.py` (IFRS/EUR Annual Reports) | Maps heterogeneous raw disclosures (SEC XBRL vs IFRS Annual Reports) into `erp_core.schema.CANONICAL_COLUMNS` in local reporting currency while preserving provenance (`value_status`, `original_currency`, `fx_rate_to_usd`). |
| **Company Orchestration & Isolation** | `src/valuation/`, `src/forecasting/`, `src/market_intelligence/`, `src/industry/`, `src/pipeline/run_ads_pipeline.py`, `src/pipeline/cross_company_validation.py` | Reads company config, calls `erp_core`, and writes isolated outputs under `data/processed/{slug}/` and `data/processed/cross_company/`. |

---

## 2. Onboarding a Third Company (e.g., `LULU` or `PUM.DE`)

1. Create `config/{TICKER}.yaml` specifying `currency`, `accounting`, `include_leases_in_debt`, `fy_end_month`, `benchmark`, `peers`, `market`, `forecast`, and `corporate_events`.
2. Provide a canonical `data/processed/{slug}/canonical_annual_history.csv` in **local reporting currency** (via `erp_core.adapters.get_statement` for US SEC filers, or a dedicated IFRS/local-GAAP adapter like `ads_normalization.py` for non-SEC issuers).
3. Run the shared `erp_core` engines (`performance`, `forecast`, `dcf`, `market_intel`, `peer_benchmarking`, `industry_metrics`, `forecast_bridge`) writing to `data/processed/{slug}/`.
4. Add `tests/test_{slug}.py` without modifying any frozen `erp_core` module or existing company outputs.
