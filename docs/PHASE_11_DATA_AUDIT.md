# Phase 11 — Data Contract & Availability Audit (`PHASE_11_DATA_AUDIT.md`)

**Date:** 2026-12-04  
**Scope:** Exact data availability across the 5 mandatory validation companies (`NKE`, `MSFT`, `HINDUNILVR.NS`, `JPM`, `ADS.DE`).

| Domain | NKE | MSFT | HINDUNILVR.NS | JPM | ADS.DE |
|---|---|---|---|---|---|
| **Historical Financials** | 20y (`FY2007–FY2026`, `USD_M`) | 7y (`FY2020–FY2026`, `USD_M`) | 4y (`INR_M`) | 4y (`jpm_banking_history`, `USD_M`) | 4y (`EUR_M`) |
| **Segment / Geo Disclosures** | `nke_segment_economics` (27 rows) + `supply_chain_exposure` (8 rows) | `msft_segment_limitations` (disclosed limitation) | `hul_disclosure_limitations` (disclosed limitation) | Banking archetype (no industrial segments) | `ads_segment_disclosures` (5 rows) + `supply_chain_exposure` (5 rows) |
| **Industry & Peer Benchmarking** | `market_share_universe` (35), `competitive_positioning_matrix` (9), `peer_financial_benchmarking` (59) | `tech_economics` (7), `tech_peer_benchmarking` (10) | `fmcg_economics` (4), `fmcg_peer_benchmarking` (14), `hul_input_cost_sensitivity` (18) | `cross_industry_comparison` (18) | `market_share_universe` (9), `peer_financial_benchmarking` (59) |
| **Forecasts (Base/Bull/Bear)** | 5y IS/BS/CF + FCFF (`FY2027–FY2031`) | 5y IS/BS/CF (`FY2027–FY2031`, split by scenario) | 5y IS/BS/CF (`FY2027–FY2031`, split by scenario) | N/A (uses 5y Residual Income schedule) | 5y IS/BS/CF (`FY2026–FY2030`, split by scenario) |
| **Valuation** | DCF + Comps + Sensitivity | DCF + Sensitivity | DCF + Sensitivity (`available_with_caveats`) | Residual Income + Sensitivity | DCF + Method A Diagnostic (`PROVISIONAL_UNADJUSTED_IFRS16`) |
| **Phase 7 Forensics** | 8y (`forensic_panel.csv`) | 8y (`forensic_panel.csv`) | Missing (not in US panel) | N/A (banking excluded) | Missing (not in US panel) |
| **Phase 8 Filings & NLP** | 8 filings, 175 risk changes, 119 guidance, 12 claims (no FinBERT) | 8 filings, 742 risk changes, 78 guidance, 23 claims (no FinBERT) | Missing (non-SEC) | Missing (not in 12-co subset) | Missing (non-SEC) |
| **Phase 9 Quant Efficiency** | 16 ticker tests + 16 strategies (`0/16 OOS supported`) | 16 ticker tests + 16 strategies (`0/16 OOS supported`) | Strategy panel only | Strategy panel only | Strategy panel only |
| **Phase 10 Thesis & Assumptions** | Full (`11` assumptions reconciled) | Full | Full | Full | Full (`PROVISIONAL_UNADJUSTED_IFRS16`) |
