# Phase 6 — Cross-Industry Architecture (`erp_core/business_models/`)

**Date:** 2026-12-04  
**Objective:** Generalize the Equity Research & Valuation Platform from a single-industry (apparel/footwear: `NKE`, `ADS.DE`) architecture to a genuinely reusable, cross-industry architecture supporting Technology (`MSFT`) and Consumer Staples / FMCG (`HINDUNILVR.NS`) without company-specific hardcoding or modifying frozen Phases 1–5 modules.

---

## 1. Five-Layer Architectural Separation

| Layer | Responsibility | Examples in Repository |
|---|---|---|
| **1. Universal Financial Core (Frozen)** | Accounting-agnostic ratios, 3-statement balance-sheet identity, WACC, FCFF/DCF, market risk, peer engine | `erp_core/performance.py`, `forecast.py`, `dcf.py`, `market_data.py`, `market_intel.py`, `peer_benchmarking.py` |
| **2. Business-Model Analytical Layer (New)** | Sector economics & driver compilers reusable across any peer in that archetype | `erp_core/business_models/common.py`, `technology.py`, `consumer_staples.py` |
| **3. Accounting-Standard Normalization** | US GAAP vs IFRS 16 vs Ind AS 116 mapping, FX translation, provenance, `unavailable` preservation | `src/fundamentals/msft_normalization.py`, `hul_normalization.py`, `ads_normalization.py` |
| **4. Company Configuration** | Ticker, exchange, FYE, accounting flags, market inputs, scenario driver assumptions | `config/NKE.yaml`, `config/ADS.yaml`, `config/MSFT.yaml`, `config/HINDUNILVR.yaml` |
| **5. Company Pipeline Orchestration** | Isolated execution & output generation (`data/processed/<slug>/`) | `src/pipeline/run_msft_pipeline.py`, `run_hul_pipeline.py`, `run_ads_pipeline.py` |

---

## 2. Business-Model Engines (`erp_core/business_models/`)

1. **`common.py`:**
   - `BusinessModelSpec` & `BUSINESS_MODEL_REGISTRY` (`apparel_footwear`, `technology_software`, `consumer_staples_fmcg`).
   - `record_metric(...)`: provenance-tagged metric builder that never converts missing values to zero.
   - `build_peer_long_rows_from_yf(...)`: shared long-schema normalizer feeding `erp_core.peer_benchmarking` without duplicating peer logic across pipelines.
2. **`technology.py`:**
   - `analyze_technology_economics(canon_hist, tech_disc)`: R&D / S&M / G&A intensity, Contract Liabilities (deferred revenue), RPO & RPO-to-revenue coverage, SBC % revenue, `fcf_ex_sbc`, `buyback_to_sbc_ratio`, Goodwill/Intangibles % assets.
   - `compute_rd_capitalization_adjustment(canon_hist, rd_series, amort_years=5)`: Damodaran-style analytical R&D capitalization bridge kept strictly separate from US GAAP reported statements.
   - `build_tech_forecast_drivers(...)`: compiles segment growth or explicit revenue growth + `rd_pct + sm_pct + ga_pct` opex decomposition + `sbc_pct` + cloud `capex_pct` into `erp_core.forecast.Assumptions`.
3. **`consumer_staples.py`:**
   - `compute_vpm_revenue_bridge(volume_growth, price_growth, mix_growth)`: multiplicative `(1+v)*(1+p)*(1+m) - 1` bridge that returns `status='unavailable'` if volume or price is undisclosed.
   - `analyze_fmcg_economics(canon_hist, fmcg_disc)`: gross margin, raw-material COGS %, A&P intensity, lean/negative working capital (`DSO`, `DIO`, `DPO`, `CCC`), inventory turnover, cash conversion, dividend payout.
   - `model_input_cost_sensitivity(...)`: COGS shock (`-200` to `+300 bps`) vs pricing pass-through (`0%`, `50%`, `80%`) margin matrix.
   - `build_fmcg_forecast_drivers(...)`: compiles VPM drivers (`volume_growth`, `price_growth`, `mix_growth`) + `ap_pct` + `other_sga_pct` into `erp_core.forecast.Assumptions`.

---

## 3. Onboarding Reusability Proof

Any second technology company (e.g., `ORCL`, `CRM`) or second FMCG company (e.g., `PG`, `NESTLEIND.NS`) can reuse `erp_core.business_models.technology` or `consumer_staples` directly by adding a YAML config and a normalization adapter—zero changes to `erp_core/`.
