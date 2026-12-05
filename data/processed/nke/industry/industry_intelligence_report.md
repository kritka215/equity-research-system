# NIKE (NKE) — PHASE 4 INDUSTRY & COMPETITIVE INTELLIGENCE REPORT

**As-Of Date:** 2026-11-20  
**Subject Company:** Nike, Inc. (`NKE`, US GAAP ASC 842, FYE May 31)  
**Scope:** Workstreams A–G built strictly on Stage 2 normalized data (`normalized_peer_financials.csv`, `normalized_nke_segments.csv`, `normalized_sourcing_concentration.csv`, `normalized_tariff_schedule.csv`).

---

## Epistemic Classification Standard
- **FACT:** Audited SEC 10-K / 20-F XBRL tags, verified Adidas/Puma Annual Report disclosures, FRED government releases, USITC tariff schedules.
- **DERIVED_FACT:** Ratios, FX translations (`DEXUSEU`, `DEXSZUS`), and segment sums computed deterministically from reported facts.
- **THIRD_PARTY_ESTIMATE:** External industry TAM figures (marked `UNAVAILABLE` where no free verifiable source exists).
- **ASSUMPTION:** Hypothetical tariff customs-to-COGS ratios and scenario shocks.
- **ANALYST_JUDGMENT:** Competitive positioning synthesis and non-destructive Forecast Bridge proposals.

---

## Workstream A — Global Industry Overview & US Retail Demand Proxy

Using verified FRED / US Census releases (`RSCCAS`, `RSAFS`, `PCE`, `CPIAUCSL`, `PCOTTINDUSDM`, `DCOILWTICO`), US Clothing & Accessories retail sales (`RSCCAS`) serve strictly as a **US retail demand proxy** (**FACT**). **2026 is a partial year** (`RSCCAS`/`RSAFS`/`CPIAUCSL` through `2026-10-01`; `PCE`/`PCOTTINDUSDM` through `2026-09-01`; `DCOILWTICO` through `2026-11-17`). Do **not** extrapolate US retail indicators into global sportswear TAM or global industry growth.

| year | rsccas_avg_m | rsccas_yoy_pct | rsafs_yoy_pct | pce_yoy_pct | cpi_yoy_pct | cotton_usd_cents_lb | wti_oil_usd_bbl | apparel_share_of_retail | is_partial_year | latest_obs_window |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 2022 | 23,398.6 | 0.0350 | 0.0906 | 0.0966 | 0.0799 | 130.1 | 94.9 | 0.0357 | False | Complete Calendar Year |
| 2023 | 23,505.1 | 0.0046 | 0.0139 | 0.0624 | 0.0413 | 95.0 | 77.6 | 0.0353 | False | Complete Calendar Year |
| 2024 | 23,707.2 | 0.0086 | 0.0105 | 0.0559 | 0.0295 | 86.7 | 76.6 | 0.0353 | False | Complete Calendar Year |
| 2025 | 24,940.7 | 0.0520 | 0.0350 | 0.0529 | 0.0263 | 77.4 | 65.4 | 0.0358 | False | Complete Calendar Year |
| 2026 | 26,116.3 | 0.0471 | 0.0467 | 0.0515 | 0.0324 | 85.5 | 87.3 | 0.0359 | True | Partial 2026 (RSCCAS/CPI thru 2026-10-01; PCE/Cotton thru 2026-09-01; WTI thru 2026-11-17) |

**Data Limitation (FACT):** Free global sportswear TAM databases (Euromonitor, Circana/NPD, Statista) are unavailable and remain marked `UNAVAILABLE`; no global market-size figure is fabricated.

---

## Workstream B — Competitive Landscape & Peer Benchmarking

Peers are organized into configurable competitive groups (`NKE` excluded from peer medians). `ADS.DE` and `PUM.DE` FY2024–FY2025 revenues and EBIT are verified against official Annual Reports; other `yfinance` balance-sheet items are explicitly labeled secondary/unverified. `ONON` (`IFRS 16`, CHF) includes a separate **lease-adjusted EBITDA proxy** (`EBITDA - lease_payments`); `ADS.DE` and `PUM.DE` remain `Not_Comparable` on lease-adjusted EBITDA because lease cash outflows are unavailable in the cached extract.

### FY2025 Latest Reported Fiscal-Year Comparison (Asynchronous Year-Ends: Feb–Dec 2025, USD Millions)
*Note: Fiscal year-ends differ materially across peers (`LULU` `2025-02-02`, `DECK`/`UAA`/`VFC` `2025-03`, `NKE` `2025-05-31`, `ADS.DE`/`PUM.DE`/`ONON`/`COLM` `2025-12-31`). These are latest-reported fiscal-year comparisons, not synchronized calendar-year comparisons.*
| ticker | peer_group | period_end | accounting_basis | revenue_usd_m | revenue_growth | gross_margin | ebit_margin_reported | ebitda_margin_reported | ebitda_margin_lease_adjusted_proxy | dio_days | lease_adjustment_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| NKE | subject | 2025-05-31 | US_GAAP_ASC842 | 46,309.0 | -0.0984 | 0.4273 | 0.0799 | 0.0967 | 0.0967 | 103.1 | US_GAAP_Native (Rent already in EBIT/EBITDA) |
| ADS.DE | direct_global | 2025-12-31 | IFRS_16 | 28,051.9 | 0.0947 | 0.5161 | 0.0829 | 0.1280 | N/A | 184.0 | Not_Comparable (IFRS_16 lease cash outflow unavailable) |
| LULU | specialist_premium | 2025-02-02 | US_GAAP_ASC842 | 10,588.1 | 0.1007 | 0.5922 | 0.2367 | 0.2788 | 0.2788 | 121.9 | US_GAAP_Native (Rent already in EBIT/EBITDA) |
| VFC | adjacent_outdoor | 2025-03-29 | US_GAAP_ASC842 | 9,504.7 | -0.0414 | 0.5349 | 0.0320 | 0.0593 | 0.0593 | 134.3 | US_GAAP_Native (Rent already in EBIT/EBITDA) |
| PUM.DE | direct_global | 2025-12-31 | IFRS_16 | 8,249.2 | -0.1353 | 0.4495 | -0.0490 | 0.0162 | N/A | 194.2 | Not_Comparable (IFRS_16 lease cash outflow unavailable) |
| UAA | athletic_sportswear | 2025-03-31 | US_GAAP_ASC842 | 5,164.3 | -0.0943 | 0.4792 | -0.0359 | -0.0096 | -0.0096 | 128.4 | US_GAAP_Native (Rent already in EBIT/EBITDA) |
| DECK | specialist_premium | 2025-03-31 | US_GAAP_ASC842 | 4,985.6 | 0.1628 | 0.5788 | 0.2365 | N/A | N/A | 86.1 | US_GAAP_Native (Rent already in EBIT/EBITDA) |
| ONON | specialist_premium | 2025-12-31 | IFRS_16 | 3,638.1 | 0.3815 | 0.6283 | 0.1251 | 0.1674 | 0.1442 | 142.8 | IFRS_16_Lease_Adjusted_Proxy (EBITDA - lease_payments; not a definitive US-GAAP equivalent) |
| COLM | adjacent_outdoor | 2025-12-31 | US_GAAP_ASC842 | 3,397.4 | 0.0085 | 0.5053 | 0.0609 | 0.0777 | 0.0777 | 149.7 | US_GAAP_Native (Rent already in EBIT/EBITDA) |

### Peer Group Medians (FY2025, Subject `NKE` Excluded)
| peer_group | metric | n_obs | median | q1 | q3 |
| --- | --- | --- | --- | --- | --- |
| adjacent_outdoor | revenue_growth | 2 | -0.0165 | -0.0290 | -0.0040 |
| adjacent_outdoor | gross_margin | 2 | 0.5201 | 0.5127 | 0.5275 |
| adjacent_outdoor | ebit_margin_reported | 2 | 0.0465 | 0.0392 | 0.0537 |
| adjacent_outdoor | ebitda_margin_reported | 2 | 0.0685 | 0.0639 | 0.0731 |
| adjacent_outdoor | ebitda_margin_lease_adjusted_proxy | 2 | 0.0685 | 0.0639 | 0.0731 |
| adjacent_outdoor | dio_days | 2 | 142.0 | 138.2 | 145.9 |
| athletic_sportswear | revenue_growth | 1 | -0.0943 | -0.0943 | -0.0943 |
| athletic_sportswear | gross_margin | 1 | 0.4792 | 0.4792 | 0.4792 |
| athletic_sportswear | ebit_margin_reported | 1 | -0.0359 | -0.0359 | -0.0359 |
| athletic_sportswear | ebitda_margin_reported | 1 | -0.0096 | -0.0096 | -0.0096 |
| athletic_sportswear | ebitda_margin_lease_adjusted_proxy | 1 | -0.0096 | -0.0096 | -0.0096 |
| athletic_sportswear | dio_days | 1 | 128.4 | 128.4 | 128.4 |
| direct_global | revenue_growth | 2 | -0.0203 | -0.0778 | 0.0372 |
| direct_global | gross_margin | 2 | 0.4828 | 0.4661 | 0.4994 |
| direct_global | ebit_margin_reported | 2 | 0.0170 | -0.0160 | 0.0499 |
| direct_global | ebitda_margin_reported | 2 | 0.0721 | 0.0441 | 0.1001 |
| direct_global | dio_days | 2 | 189.1 | 186.6 | 191.6 |
| specialist_premium | revenue_growth | 3 | 0.1628 | 0.1317 | 0.2721 |
| specialist_premium | gross_margin | 3 | 0.5922 | 0.5855 | 0.6103 |
| specialist_premium | ebit_margin_reported | 3 | 0.2365 | 0.1808 | 0.2366 |
| specialist_premium | ebitda_margin_reported | 2 | 0.2231 | 0.1952 | 0.2510 |
| specialist_premium | ebitda_margin_lease_adjusted_proxy | 2 | 0.2115 | 0.1778 | 0.2452 |
| specialist_premium | dio_days | 3 | 121.9 | 104.0 | 132.3 |

**ANALYST_JUDGMENT:** Specialist challengers (`LULU` `23.7%` EBIT margin, `DECK` `23.6%`, `ONON` `12.5%` EBIT / `62.8%` GM) dramatically outperform legacy global scale peers (`NKE` `8.0%`, `ADS.DE` `8.3%`, `PUM.DE` `-4.9%`, `UAA` `-3.6%`), confirming that category focus and full-price scarcity — rather than raw scale — currently govern industry profitability.

---

## Workstream C — Tracked-Universe Share & Competitive Positioning

**CRITICAL DENOMINATOR CAVEAT:** Because no free comprehensive global TAM exists (`third_party_tam_share = UNAVAILABLE`), the table below reports **Selected 9-Company Public Sample Share ONLY** (`tracked_universe_hhi = 2,280.8` on `$119,888.3M` combined FY2025 revenue). It excludes private/regional competitors (New Balance, Anta, Li-Ning, Skechers, Asics) and **is NOT industry market share**.

| ticker | peer_group | revenue_usd_m | tracked_universe_share | tam_share_status |
| --- | --- | --- | --- | --- |
| NKE | subject | 46,309.0 | 0.3863 | UNAVAILABLE (No free verifiable global TAM) |
| ADS.DE | direct_global | 28,051.9 | 0.2340 | UNAVAILABLE (No free verifiable global TAM) |
| LULU | specialist_premium | 10,588.1 | 0.0883 | UNAVAILABLE (No free verifiable global TAM) |
| VFC | adjacent_outdoor | 9,504.7 | 0.0793 | UNAVAILABLE (No free verifiable global TAM) |
| PUM.DE | direct_global | 8,249.2 | 0.0688 | UNAVAILABLE (No free verifiable global TAM) |
| UAA | athletic_sportswear | 5,164.3 | 0.0431 | UNAVAILABLE (No free verifiable global TAM) |
| DECK | specialist_premium | 4,985.6 | 0.0416 | UNAVAILABLE (No free verifiable global TAM) |
| ONON | specialist_premium | 3,638.1 | 0.0303 | UNAVAILABLE (No free verifiable global TAM) |
| COLM | adjacent_outdoor | 3,397.4 | 0.0283 | UNAVAILABLE (No free verifiable global TAM) |

### Homogeneous Peer-Group Sample Shares (FY2025)
| peer_group | ticker | revenue_usd_m | group_sample_share | group_sample_hhi |
| --- | --- | --- | --- | --- |
| adjacent_outdoor | COLM | 3,397.4 | 0.2633 | 6,120.4 |
| adjacent_outdoor | VFC | 9,504.7 | 0.7367 | 6,120.4 |
| athletic_sportswear | UAA | 5,164.3 | 1.0000 | 10,000.0 |
| direct_global | ADS.DE | 28,051.9 | 0.7728 | 6,487.9 |
| direct_global | PUM.DE | 8,249.2 | 0.2272 | 6,487.9 |
| specialist_premium | DECK | 4,985.6 | 0.2595 | 4,069.4 |
| specialist_premium | LULU | 10,588.1 | 0.5511 | 4,069.4 |
| specialist_premium | ONON | 3,638.1 | 0.1894 | 4,069.4 |
| subject | NKE | 46,309.0 | 1.0000 | 10,000.0 |

---

## Workstream D — Product, Geographic & Channel Segment Analysis

Product, Geography, and Channel are reconciled **independently** against consolidated GAAP revenue (`normalized_nke_segments.csv`). Unverified FY2025–FY2026 sub-segments are marked `unavailable` rather than estimated, and FY2024 differences are preserved neutrally as `unreconciled_difference`.

| dimension | fiscal_year | n_segments | dimension_sum_usd_m | consolidated_revenue_usd_m | reconciliation_diff_usd_m | reconciliation_status | data_statuses_present |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Channel | 2024 | 2 | 51,362.0 | 51,362.0 | 0.0000 | reconciled | calculated,reported |
| Channel | 2025 | 2 | N/A | 46,309.0 | N/A | incomplete_dimension_disclosures | reported,unavailable |
| Channel | 2026 | 2 | 45,200.0 | 46,398.0 | 1,198.0 | unreconciled_difference | reported |
| Geography | 2024 | 4 | 49,500.0 | 51,362.0 | 1,862.0 | unreconciled_difference | reported |
| Geography | 2025 | 4 | N/A | 46,309.0 | N/A | incomplete_dimension_disclosures | reported,unavailable |
| Geography | 2026 | 4 | N/A | 46,398.0 | N/A | incomplete_dimension_disclosures | reported,unavailable |
| Product | 2024 | 3 | 50,126.0 | 51,362.0 | 1,236.0 | unreconciled_difference | reported |
| Product | 2025 | 3 | N/A | 46,309.0 | N/A | incomplete_dimension_disclosures | unavailable |
| Product | 2026 | 3 | N/A | 46,398.0 | N/A | incomplete_dimension_disclosures | reported,unavailable |

---

## Workstream E — Supply Chain & Tariff Sensitivity

Disclosed FY2024 10-K Item 1 manufacturing unit shares (`Vietnam 50%` Footwear / `28%` Apparel; `Indonesia 27%` Footwear; `China 18%` Footwear / `16%` Apparel) measure **unit concentration only** — not US import share or customs value. Hypothetical gross-margin sensitivities below are explicitly labelled **`MODELLED_SENSITIVITY_NOT_REPORTED_COST`** (assuming `42%` US revenue share and `0.65` FOB-to-COGS ratio):

### Disclosed Manufacturing Unit Concentration (FACT)
| fiscal_year | product_category | origin_country | share_of_units_pct | disclosure_status |
| --- | --- | --- | --- | --- |
| 2024 | Footwear | Vietnam | 0.5000 | reported |
| 2024 | Footwear | Indonesia | 0.2700 | reported |
| 2024 | Footwear | China | 0.1800 | reported |
| 2024 | Footwear | Other | 0.0500 | calculated |
| 2024 | Apparel | Vietnam | 0.2800 | reported |
| 2024 | Apparel | China | 0.1600 | reported |
| 2024 | Apparel | Cambodia | 0.1500 | reported |
| 2024 | Apparel | Other | 0.4100 | calculated |

### Modelled Tariff Margin Sensitivity Scenarios (ASSUMPTION / ESTIMATE)
| scenario_label | origin_country | product_category | incremental_rate_shock | estimated_tariff_cost_usd_m | gross_margin_impact_bps | status |
| --- | --- | --- | --- | --- | --- | --- |
| Vietnam Footwear +10% Baseline | Vietnam | Footwear | 0.1000 | 361.5 | -77.9 | MODELLED_SENSITIVITY_NOT_REPORTED_COST |
| Vietnam Footwear +25% Moderate | Vietnam | Footwear | 0.2500 | 903.9 | -194.8 | MODELLED_SENSITIVITY_NOT_REPORTED_COST |
| Vietnam Footwear +46% Reciprocal | Vietnam | Footwear | 0.4600 | 1,663.1 | -358.4 | MODELLED_SENSITIVITY_NOT_REPORTED_COST |
| China Footwear +10% EO Add-on | China | Footwear | 0.1000 | 130.2 | -28.1 | MODELLED_SENSITIVITY_NOT_REPORTED_COST |

---

## Workstream F — Brand Strength, Pricing Power & Distribution Proxies

The table below reports **financial proxies** (`gross_margin` level & 5Y stability, `dio_days`, `sga_pct_rev`) across FY2021–FY2025. **Methodology Caveat:** Gross margin and DIO differences are **not standalone proof of pricing power or brand equity**—they are heavily influenced by DTC vs wholesale channel mix (`LULU` DTC-dominant vs `NKE` wholesale-heavy) and product category mix (`ONON` ultra-premium running). Direct brand-equity evidence (NPS scores, brand-equity surveys, resale premiums, full-price sell-through %) is **unavailable** from free SEC filings and is not fabricated.

| ticker | peer_group | accounting_basis | fy25_gross_margin | gm_5y_mean | gm_5y_std | fy25_dio_days | dio_5y_mean | fy25_sga_pct_rev | fy25_ebit_margin |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| ONON | specialist_premium | IFRS_16 | 0.6283 | 0.5969 | 0.0246 | 142.8 | 188.3 | 0.5032 | 0.1251 |
| LULU | specialist_premium | US_GAAP_ASC842 | 0.5922 | 0.5732 | 0.0160 | 121.9 | 128.7 | 0.3553 | 0.2367 |
| DECK | specialist_premium | US_GAAP_ASC842 | 0.5788 | 0.5377 | 0.0315 | 86.1 | 98.3 | 0.3423 | 0.2365 |
| VFC | adjacent_outdoor | US_GAAP_ASC842 | 0.5349 | 0.5290 | 0.0114 | 134.3 | 121.3 | 0.4935 | 0.0320 |
| ADS.DE | direct_global | IFRS_16 | 0.5161 | 0.4930 | 0.0222 | 184.0 | 167.6 | 0.4369 | 0.0829 |
| COLM | adjacent_outdoor | US_GAAP_ASC842 | 0.5053 | 0.5026 | 0.0086 | 149.7 | 164.9 | 0.4423 | 0.0609 |
| UAA | athletic_sportswear | US_GAAP_ASC842 | 0.4792 | 0.4628 | 0.0157 | 128.4 | 125.0 | 0.5038 | -0.0359 |
| PUM.DE | direct_global | IFRS_16 | 0.4495 | 0.4569 | 0.0065 | 194.2 | 170.5 | 0.5004 | -0.0490 |
| NKE | subject | US_GAAP_ASC842 | 0.4273 | 0.4432 | 0.0125 | 103.1 | 105.9 | 0.3474 | 0.0799 |

**ANALYST_JUDGMENT:** Nike's FY2025 gross margin (`42.7%`) trails `ONON` (`62.8%`), `LULU` (`59.2%`), `DECK` (`57.9%`), and `ADS.DE` (`51.6%`), while NKE's `DIO` (`103.1` days) sits higher than `DECK` (`86.1` days), consistent with promotional clearance and channel-mix differences rather than direct brand-survey proof.

---

## Workstream G — Structural Risks & Non-Destructive Forecast Bridge

### Industry Risk Register
| risk_id | category | risk_name | transmission_channel | likelihood | impact | evidence_ref |
| --- | --- | --- | --- | --- | --- | --- |
| RISK-01 | Competitive / Share | Specialist Running & Athleisure Share Erosion | Revenue Growth & Mix | High | High | EV-01 |
| RISK-02 | Trade / Supply Chain | US Reciprocal / Section 301 Tariffs on Vietnam & China | COGS & Gross Margin | Medium-High | High | EV-02 |
| RISK-03 | Pricing / Inventory | Promotional Clearance Drag vs Full-Price Specialists | Gross Margin & DIO | Medium | Medium-High | EV-03 |
| RISK-04 | Geography / Macro | Greater China Demand Softness & Local Competition | Regional Revenue & EBIT | Medium-High | High | EV-04 |
| RISK-05 | Channel Transition | DTC Reset & Wholesale Shelf-Space Rebuilding Lag | SG&A Leverage & Revenue | Medium | Medium | EV-05 |

### Research-to-Model Forecast Bridge (`PENDING_ANALYST_REVIEW` — Phase 2 Unmodified)
*Classification:* `BR-01` is a **hypothetical tariff sensitivity scenario** (zero pass-through, unmitigated); `BR-02` and `BR-03` are **operational monitoring proposals** requiring analyst judgment before any Phase 2 override.
| bridge_id | finding_id | target_scenario | driver_name | fiscal_years | phase2_baseline_value | proposed_adjustment | proposed_new_value | confidence | approval_status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| BR-01 | EV-02 | Base | gross_margin | 2027 | 0.4280 | -0.0075 | 0.4205 | Medium | PENDING_ANALYST_REVIEW |
| BR-02 | EV-01 | Base | revenue_growth | 2027 | -0.0800 | -0.0100 | -0.0900 | Medium | PENDING_ANALYST_REVIEW |
| BR-03 | EV-03 | Base | dio_days | 2029 | 103.3 | -8.3000 | 95.0 | Medium | PENDING_ANALYST_REVIEW |

---

## Generated Charts
01_industry_macro_demand.png, 02_peer_growth_vs_ebit.png, 03_brand_pricing_gm_dio.png, 04_nke_segment_dimensions.png, 05_supply_chain_sourcing_tariffs.png, 06_tracked_sample_share_trajectory.png
