# Phase 8 — Methodology Overview

## 1. Corpus Construction & Section Segmentation
- **Source:** Official SEC EDGAR `10-K` and `10-Q` primary HTML/iXBRL documents (`src/text_intelligence/ingest_filing_text.py`), cached locally under `data/raw/sec/filings/`.
- **HTML / iXBRL Cleaning:** `erp_core/text_intelligence/text_cleaning.py` removes `<ix:header>`, `<ix:hidden>`, `display:none`, `<script>`, `<style>`, page numbers, and Table-of-Contents boilerplate while preserving block-level paragraph boundaries.
- **Numeric Table Filtering:** Paragraphs with <45% alphabetic characters or <6 alphabetic words are excluded so tabular financial schedules do not distort prose NLP ratios.
- **Section Boundary Detection:** `erp_core/text_intelligence/filing_parser.py` locates all candidate `Item 1`, `Item 1A`, `Item 7`, `Item 7A` (10-K) and `Part I Item 2`, `Part II Item 1A` (10-Q) headings and selects the body span (>= 400 chars), skipping short Table-of-Contents entries.

## 2. Point-in-Time Discipline
- Every document and extracted record carries both `period_end` and `filing_date`.
- Subsequent financial outcome validation (`erp_core/text_intelligence/claim_validation.py`) strictly requires `outcome_period_end > claim.period_end`. Filings without a closed subsequent fiscal year in `raw_canonical_panel.csv` are marked `pending_future_period`.
