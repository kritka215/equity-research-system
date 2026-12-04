# Changelog — Integrated Equity Research & Valuation Intelligence System

## [Phase 10] — 2026-12-04 (Integrated Investment Thesis & Automated Equity Research Reporting)
### Added
- `config/integrated_research.yaml`, `erp_core/integrated_research/`: Company-agnostic integrated research orchestrator (`common.py`, `orchestration.py`, `macro_transmission.py`, `assumption_register.py`, `scenario_valuation.py`, `thesis_engine.py`, `evidence_monitor.py`, `report_builder.py`).
- `src/integrated_research/build_integrated_research.py`: Single-ticker end-to-end runner generating versioned JSON, CSV, Markdown, and PDF (`matplotlib PdfPages`) research packages under `data/processed/integrated_research/` across `NKE`, `MSFT`, `HINDUNILVR.NS`, `JPM`, and `ADS.DE`.
- `tests/integrated_research/`: `4` test modules (`5` Phase 10 tests; **118/118** total tests passing across Phases 1–10).
- `docs/`: `PHASE_10_ARCHITECTURE.md`, `PHASE_10_VALIDATION_AUDIT.md`, `PHASE_10_HANDOVER.md`, `PHASE_10_FINAL_SIGNOFF_CHECK.md`, `PHASE_10_INDEPENDENT_AUDIT.md`, `PHASE_10_DEFECT_REGISTER.md`, `PHASE_10_AUDIT_HANDOVER.md`.
- **Final Backend Closure (Phases 1–10):** Added `BACKEND_FINAL_STATUS.md`, `BACKEND_OPERATIONS_GUIDE.md`, `BACKEND_API_AND_DATA_CONTRACTS.md`, `BACKEND_FINAL_SIGNOFF.md`, and `PHASE_11_FRONTEND_HANDOVER.md`. Backend frozen: **Phases 1–9 Signed Off; Phase 10 Conditionally Complete**.

## [Phase 9] — 2026-12-04 (Market Efficiency & Backtesting Engine)
### Added
- `config/backtesting.yaml`, `erp_core/backtesting/`: Company-agnostic market efficiency, point-in-time factor/signal research, drifting-weight portfolio backtester, execution/cost accounting, HAC evaluation, and IS/OOS robustness (`common.py`, `calendar.py`, `point_in_time.py`, `returns.py`, `efficiency.py`, `factors.py`, `signals.py`, `portfolio.py`, `execution.py`, `backtester.py`, `evaluation.py`, `robustness.py`, `reporting.py`).
- `src/backtesting/`: `run_efficiency_analysis.py`, `run_factor_research.py`, `run_signal_backtests.py`, `run_robustness_audit.py`, `build_backtesting_suite.py` generating `19` research outputs under `data/processed/backtesting/` (`624` efficiency tests, `9` signal IC evaluations, `16` factor strategies, `20,703` logged trades).
- `tests/backtesting/`: `17` unit, integration, split-factor, OOS-classification, and synthetic look-ahead-leakage tests (**113/113** total tests passing).
- `docs/`: `PHASE_9_ARCHITECTURE_AND_DATA_AUDIT.md`, `PHASE_9_METHODOLOGY.md`, `PHASE_9_IMPLEMENTATION_PLAN.md`, `PHASE_9_VALIDATION_AUDIT.md`, `PHASE_9_HANDOVER.md`, `PHASE_9_FINAL_SIGNOFF_CHECK.md`, `PHASE_9_FINAL_VALIDATION_AUDIT.md`, `PHASE_9_FINAL_HANDOVER.md`, `PHASE_9_FINAL_SIGNOFF.md`.
- Phase 9 Final Remediation (`F9-01`–`F9-03`): Fixed `value_earnings_yield` split-factor market-cap multiplication (`px * sh * cum_split_factor`), tightened `classify_strategy()` so non-FDR-significant survivor beta is not labeled `economically_meaningful` (`13` `not_supported`, `3` `exploratory`), and added 95% Sharpe/alpha CIs + ticker concentration metrics. Phase 9 **CONDITIONALLY COMPLETE — ACCEPTED LIMITATIONS REMAIN**.

## [Phase 8] — 2026-12-04 (NLP & Text Intelligence Engine)
### Added
- `erp_core/text_intelligence/`: Company-agnostic NLP engines (`common.py`, `schemas.py`, `text_cleaning.py`, `filing_parser.py`, `loughran_mcdonald.py`, `finbert.py`, `sentiment.py`, `guidance_extraction.py`, `guidance_timeline.py`, `risk_factor_extraction.py`, `risk_factor_changes.py`, `management_claims.py`, `claim_validation.py`, `report.py`).
- `config/text_intelligence.yaml`, `src/text_intelligence/`: SEC EDGAR `10-K` / `10-Q` ingestion & text intelligence pipelines across 12 multi-sector companies (**93/93** filings parsed, `15,253` paragraphs, `1,047` guidance items, `3,931` risk blocks, `2,584` YoY risk changes, `366` MD&A claims audited with strict period-comparability guards against Phase 7 `raw_canonical_panel.csv`: `17` supported, `1` partially_supported, `6` contradicted, `57` neutral, `89` requires_review, `28` unavailable_realized_metric, `168` pending_future_period; `100` human-validation rows `pending_human_annotation`).
- `data/external/loughran_mcdonald/Loughran-McDonald_MasterDictionary_1993-2025.csv`: Official Notre Dame SRAF dictionary; FinBERT gracefully marked `unavailable_dependency` without fabrication.
- `tests/`: 18 Phase 8 unit, integration, multi-format heading, comparability, and point-in-time tests (**96/96** total tests passing).
- `docs/`: `PHASE_8_ARCHITECTURE.md`, `PHASE_8_METHODOLOGY.md`, `PHASE_8_SENTIMENT_ANALYSIS.md`, `PHASE_8_GUIDANCE_EXTRACTION.md`, `PHASE_8_RISK_FACTOR_ANALYSIS.md`, `PHASE_8_MANAGEMENT_CLAIMS.md`, `PHASE_8_VALIDATION_AUDIT.md`, `PHASE_8_FINAL_SIGNOFF_CHECK.md`, `PHASE_8_HANDOVER.md`.

## [Phase 7] — 2026-12-04 (Forensic Accounting & Financial Credibility Engine)
### Added
- `erp_core/forensics/`: Company-agnostic forensic engines (`common.py`, `beneish.py`, `sloan.py`, `piotroski.py`, `altman.py`, `reality_checks.py`, `universe.py`, `report.py`).
- `config/forensic_universe.yaml`, `src/forensics/`: 37-company US non-financial universe (`263` company-years, `7,375` SEC EDGAR earliest-10-K point-in-time provenance rows, `350` reality-check flags) outputting to `data/processed/forensics/`.
- `tests/`: `test_beneish.py`, `test_sloan.py`, `test_piotroski.py`, `test_altman.py`, `test_reality_checks.py`, `test_phase7_universe.py`, `test_phase7_integration.py` (**73/73** total tests passing).
- `docs/`: `PHASE_7_ARCHITECTURE.md`, `PHASE_7_METHODOLOGY.md`, `PHASE_7_UNIVERSE_SELECTION.md`, `PHASE_7_DATA_DICTIONARY.md`, `PHASE_7_MANUAL_VALIDATION.md`, `PHASE_7_VALIDATION_AUDIT.md`, `PHASE_7_HANDOVER.md`, `PHASE_7_FINAL_INDEPENDENT_AUDIT.md`, `PHASE_7_REMEDIATION_REPORT.md`, `PHASE_7_POST_REMEDIATION_VALIDATION.md`.
- Phase 7 Remediation & Surgical EBIT Correction (`D7-01`–`D7-05`): `CostOfRevenue` priority fix (`CAT`), split-consistent historical market cap (`data/raw/splits/`), Altman `Z''` reclassification, and `derive_operating_income_safely` guard (`JNJ`/`MRK`/`PFE`/`HON`/`CVX`/`XOM` preserved as `requires_review`, `NKE`/`DE` retained; **78/78** total tests passing). Phase 7 **SIGNED OFF & FROZEN**.

## [Phase 6] — 2026-12-04 (Cross-Industry Generalization & Business-Model Validation)
### Added
- `erp_core/business_models/`: Reusable business-model analytical engines (`common.py`, `technology.py`, `consumer_staples.py`).
- `config/MSFT.yaml`, `src/fundamentals/msft_normalization.py`, `src/pipeline/run_msft_pipeline.py`: Microsoft (`MSFT`, US GAAP, USD, FYE June 30, SEC EDGAR `CIK0000789019`, `FY2020–FY2026`) + tech peer benchmarking (`GOOGL`, `AMZN`, `ORCL`, `CRM`, `ADBE`).
- `config/HINDUNILVR.yaml`, `src/fundamentals/hul_normalization.py`, `src/pipeline/run_hul_pipeline.py`: Hindustan Unilever (`HINDUNILVR.NS`, Ind AS 116, INR, FYE March 31, `FY2023–FY2026`) + Indian/global FMCG peer benchmarking (`NESTLEIND.NS`, `BRITANNIA.NS`, `ITC.NS`, `GODREJCP.NS`, `PG`, `CL`, `NESN.SW`).
- `src/pipeline/cross_industry_validation.py`: 4-company cross-industry validation (`NKE`, `ADS.DE`, `MSFT`, `HINDUNILVR.NS`) -> `data/processed/cross_industry/`.
- `docs/PHASE_6_BANKING_FRAMEWORK_FEASIBILITY.md`, `docs/PHASE_6_BANKING_VALUATION.md`, `docs/PHASE_6_INDEPENDENT_AUDIT.md`, and full Phase 6 documentation (`PHASE_6_ARCHITECTURE.md`, `PHASE_6_MICROSOFT_ANALYSIS.md`, `PHASE_6_HUL_ANALYSIS.md`, `PHASE_6_CROSS_INDUSTRY_VALIDATION.md`, `PHASE_6_VALIDATION_AUDIT.md`, `PHASE_6_HANDOVER.md`).
- `erp_core/banking/`, `config/JPM.yaml`, `src/fundamentals/jpm_normalization.py`, `src/pipeline/run_jpm_pipeline.py`: JPMorgan Chase (`JPM`, `CIK 0000019617`) banking performance & Residual Income valuation (`$264.25/sh`, `2.08x P/BV`).
- Remediation closures (`F6-05`, `F6-06`, `F6-03`, `F6-10`): HUL continuing-operations Net Income (`₹106,520M`) + Annual Report reconciliation (`hul_annual_report_reconciliation.csv`), MSFT year-end vs avg IC ROIC labels, and annual-average FX peer flow translation.
- `tests/test_phase6_cross_industry.py`: Phase 6 cross-industry, remediation & banking test suite (**61/61** total tests passing).

## [Phase 5] — 2026-12-04 (Multi-Company Portability: Adidas `ADS.DE`)
### Added
- `config/ADS.yaml`: Adidas (`ADS.DE`, XETRA, `EUR`, `IFRS 16`, `include_leases_in_debt: true`, `^GDAXI`, Euro Bund/3M rates).
- `src/fundamentals/ads_normalization.py`: Adidas IFRS/EUR normalization (`FY2022–FY2025`) with `DEXUSEU` FX translation and provenance.
- `src/pipeline/run_ads_pipeline.py`: Unified Phases 1–4 execution for `ADS.DE` outputting to `data/processed/ads/`.
- `src/pipeline/cross_company_validation.py`: `NKE` vs `ADS.DE` comparison (`data/processed/cross_company/`).
- `tests/test_phase5_multicompany.py`: 6 multi-company tests (44/44 total tests passing).
- `docs/MULTI_COMPANY_ARCHITECTURE.md`, `docs/PHASE_5_VALIDATION_AUDIT.md`, `docs/PHASE_5_HANDOVER.md`.

## [Phase 4] — 2026-12-04 (As-Of 2026-11-20)
### Added
- `erp_core/peer_benchmarking.py`, `erp_core/industry_metrics.py`, `erp_core/forecast_bridge.py`: Company-agnostic Phase 4 engines for configurable peer benchmarking (US GAAP ASC 842 vs IFRS 16), tracked-universe & homogeneous group sample shares, 3-dimension segment reconciliation, tariff sensitivity modeling, 14-field evidence provenance, and non-destructive Forecast Bridge.
- `src/industry/`: `stage1_data_audit.py`, `normalize_industry_data.py`, `build_industry_intelligence.py`, `visualizations.py`, `report.py`.
- `data/raw/peers/*_companyfacts.json`: Cached SEC CompanyFacts for `LULU`, `DECK`, `COLM`, `UAA`, `VFC`, `ONON`.
- `data/external/industry/`: Official Adidas/Puma annual report verification (`ifrs_official_verification.csv`), NKE 10-K segment & sourcing disclosures, and verified USITC tariff schedule.
- `data/processed/nke/industry/`: Full Stage 1–3 datasets, 6 PNG charts, `forecast_bridge.csv`, `industry_evidence_register.csv`, `industry_source_register.csv`, and `industry_intelligence_report.md`.
- `tests/test_phase4_industry.py`: 10 Phase 4 tests (38/38 total tests passing).
- `docs/PHASE_4_VALIDATION_AUDIT.md` & `docs/PHASE_4_HANDOVER.md`.

## [Phase 3] — 2026-11-25 (As-Of 2026-11-20)
### Added
- `erp_core/market_intel.py`: Company-agnostic historical performance, time-varying risk-free Sharpe/Sortino/Treynor, downside deviation over all observations, drawdown episode decomposition, rolling 1Y/3Y OLS beta with 95% CIs, up/down capture, tracking error, information ratio, and dividend-yield consistency check.
- `erp_core/event_study.py`: Company-agnostic SEC 8-K Item 2.02 extractor with `US/Eastern` 16:00 close mapping, `[-250, -30]` market-model estimation excluding overlapping `[-5, +5]` windows (`>= 100` obs), market-adjusted return robustness, cross-sectional t-test and exact binomial sign test, and strictly prior-data seasonal random-walk SUE.
- `erp_core/macro.py`: Cached FRED CSV ingestion with retry/backoff, `DTB3` time-varying daily risk-free rate builder, daily-to-monthly alignment and stationary transformations, and pre-specified lag `{0, 1, 3}` month sensitivity analysis.
- `src/market_intelligence/build_market_intelligence.py`: Thin Phase 3 orchestration script for `NKE` generating 19 CSVs, 8 PNG charts, and `market_intelligence_report.md` in `data/processed/nke/market_intelligence/`.
- `data/raw/peers/*.json`: SEC submissions JSONs for `LULU`, `DECK`, `COLM`, `UAA`, `VFC`.
- `data/raw/macro/*.csv`: Cached FRED series (`DGS10`, `DGS2`, `T10Y2Y`, `DTB3`, `FEDFUNDS`, `CPIAUCSL`, `CPILFESL`, `PCE`, `RSAFS`, `RSCCAS`, `UMCSENT`, `DTWEXBGS`, `DEXCHUS`, `DCOILWTICO`, `PCOTTINDUSDM`).
- `tests/test_core.py`: Added 14 Phase 3 unit & integration tests (9 core + 5 audit edge-case tests; 28/28 total passing).
- `docs/PHASE_3_QUANTITATIVE_AUDIT.md`: Independent Phase 3 audit and post-fix sign-off.
- `docs/PHASE_3_HANDOVER.md`: Phase 3 handover and sign-off documentation.
- `data/processed/nke/market_intelligence/event_reconciliation_56.csv`: Complete 56-event Item 2.02 reconciliation (`44` unique quarterly earnings + `12` excluded supplemental filings).

### Modified
- `config/NKE.yaml`: Pinned `as_of: "2026-11-20"`, `history_start: "2014-01-01"`, `secondary_benchmarks: [XLY, XRT]`, `peers_cik`, `macro_series`, hand-coded `guidance_events` (with source URLs), and `non_earnings_events` (announcement dates + confounding notes).
- `data/raw/prices/`: Extended `LULU`, `DECK`, `COLM`, `UAA`, `VFC`, `XLY`, `XRT` price histories back to `2014-01-02` through `as_of: 2026-11-20`.

### Preserved (Unchanged / Frozen)
- `erp_core/dcf.py`, `erp_core/forecast.py`, `erp_core/adapters.py`, `erp_core/schema.py`, `erp_core/performance.py`, `erp_core/comps.py`, `erp_core/market_data.py`
- `src/valuation/build_valuation.py` (Phase 1)
- `src/forecasting/build_forecast.py` (Phase 2)
