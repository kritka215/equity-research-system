# Phase 8 — Validation & Audit Report

## 1. Automated Verification Summary
- **Test Suite:** `.\.venv\Scripts\python.exe -m pytest tests/ -q` -> **96/96 passed** (78 frozen Phases 1–7 tests + 18 Phase 8 tests).
- **Filing Parse Coverage:** **93/93** SEC `10-K` and `10-Q` filings parsed (`15,253` paragraphs across all 12 target companies: `AAPL`, `AMZN`, `CAT`, `INTC`, `JNJ`, `KO`, `MSFT`, `NKE`, `NVDA`, `VZ`, `WMT`, `XOM`).
- **Point-in-Time Checks:**
  - `filing_date_ge_period_end`: **PASS** (`True` across all 93 filings).
  - `claim_outcome_point_in_time`: **PASS** (`True` — all validated claims strictly evaluate `outcome_period_end > claim.period_end`).

## 2. Filing Reconciliation (93/93)
- Every single ingested filing (`93/93`) achieved `parse_status == "parsed"`.
- **INTC Resolution:** Fixed by adding multi-line `Item X.\nTitle` support and Integrated Form 10-K standalone body heading fallbacks (`Risk Factors`, `Management's Discussion and Analysis`, `Quantitative and Qualitative Disclosures About Market Risk`), plus mapping `Our Strategy` to an explicitly labeled `Item 1 Equivalent` (`Our Products` in 2022–2023 is already captured inside `Item 7`). All 4 `INTC` `10-K`s (`2022–2025`) now report `Item 1 Equivalent|Item 1A|Item 7|Item 7A`.
- **MSFT Resolution:** Fixed by tolerating small-caps HTML span splits (`B USINESS`, `RI SK` / `RIS K FACTORS`). `MSFT` now parses `8/8` filings including `Item 1A` across all `10-K` and `10-Q` filings.

## 3. Quantitative Pipeline Outputs & Provenance (`data/processed/text_intelligence/`)
- **Sentiment (`sentiment_paragraph_level.parquet`):** `15,250` paragraphs scored with official Notre Dame SRAF `Loughran-McDonald_MasterDictionary_1993-2025.csv`; `253` timeline rows (`sentiment_company_timeline.csv`).
- **FinBERT (`finbert_status`):** Explicitly marked `unavailable_dependency` (`torch` and `transformers` absent in Python 3.14 `.venv`). All FinBERT probability columns remain `NaN`; zero fabricated outputs.
- **Guidance (`guidance_extractions.parquet`):** `1,052` guidance items extracted, 100% retaining exact `doc_id`, `paragraph_id`, `accession_number`, `filing_date`, `period_end`, and `section_code` provenance.
- **Risk Factors (`risk_factor_database.parquet`):** `3,931` risk blocks extracted and `2,584` YoY change comparisons (`risk_factor_changes.csv`), 100% retaining exact `doc_id`, `paragraph_id`, `accession_number`, `filing_date`, `period_end`, and `section_code` provenance.
- **Management Claims (`claim_outcome_validation.csv`):** `366` MD&A claims audited for period comparability and confounding statements against Phase 7 `raw_canonical_panel.csv` (`17` `supported`, `1` `partially_supported`, `6` `contradicted`, `57` `neutral`, `89` `requires_review`, `28` `unavailable_realized_metric`, `168` `pending_future_period`). See [PHASE_8_FINAL_SIGNOFF_CHECK.md](PHASE_8_FINAL_SIGNOFF_CHECK.md).
- **Manual Validation Dataset (`manual_validation_dataset.csv`):** `100` real filing observations stratified across `sentiment` (`30`), `guidance` (`25`), `risk_changes` (`25`), and `management_claims` (`20`), all preserved with `human_label = "pending_human_annotation"` and no manufactured precision/recall/F1 metrics.
