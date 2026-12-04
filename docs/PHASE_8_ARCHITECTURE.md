# Phase 8 — NLP & Text Intelligence Engine Architecture

## 1. Purpose & Design Principles

Phase 8 extends the Equity Research & Valuation Platform with an institutional-grade, company-agnostic **NLP & Text Intelligence Engine**. It extracts structured signals from official SEC EDGAR filings (`10-K` and `10-Q`), evaluates sentiment and tone shifts, parses quantitative and qualitative management guidance, tracks year-over-year risk factor evolution, and links management claims in MD&A to realized financial outcomes from Phases 1–7.

### Core Architectural Principles
1. **Strict Isolation from Frozen Phases 1–7:** All core analytical modules live under `erp_core/text_intelligence/`, orchestration scripts under `src/text_intelligence/`, configuration in `config/text_intelligence.yaml`, and outputs under `data/processed/text_intelligence/`. No Phases 1–7 code, config, or datasets are modified.
2. **Company-Agnostic Engine:** `erp_core/text_intelligence/` contains zero hardcoded company names or tickers. Company metadata and CIKs are resolved from `config/forensic_universe.yaml`.
3. **Point-in-Time Integrity:** Every document, paragraph, guidance item, risk factor, and claim preserves both `period_end` (fiscal period covered) and `filing_date` (when the filing became public on SEC EDGAR). Outcome validation only pairs a claim with financial periods whose `period_end` is strictly subsequent to the claim's `period_end` (or `filing_date` for point-in-time alignment).
4. **No Fabricated Data or Labels:**
   - All filing text is ingested from real SEC EDGAR submissions.
   - Lexicon sentiment uses the official University of Notre Dame SRAF `Loughran-McDonald_MasterDictionary_1993-2025.csv`.
   - FinBERT (`ProsusAI/finbert`) is invoked only when `transformers`, `torch`, and model weights are genuinely available; otherwise `finbert_status` is explicitly marked `unavailable_dependency` and FinBERT scores remain `NaN`.
   - The 100-observation manual validation dataset is constructed from real extracted filing text with `human_label = "pending_human_annotation"`—never auto-filled or fabricated.

---

## 2. Package & Pipeline Layout

```
config/
  text_intelligence.yaml               # Phase 8 configuration

erp_core/text_intelligence/
  __init__.py                          # Public package exports
  common.py                            # Config loading, hashing, deterministic IDs, date helpers
  schemas.py                           # Canonical dataclass / column schemas & validators
  text_cleaning.py                     # HTML/iXBRL stripping, boilerplate removal, paragraph splitting
  filing_parser.py                     # 10-K / 10-Q section boundary parser (Item 1, 1A, 7, 7A, etc.)
  loughran_mcdonald.py                 # Official LM Master Dictionary loader + negation-aware scorer
  finbert.py                           # ProsusAI/finbert adapter with honest unavailable handling
  sentiment.py                         # Unified paragraph & filing-level sentiment + YoY/QoQ deltas
  guidance_extraction.py               # Regex + context-window quantitative & qualitative guidance parser
  guidance_timeline.py                 # Guidance revision tracking & management specificity/credibility
  risk_factor_extraction.py            # Item 1A individual risk decomposition & taxonomy classification
  risk_factor_changes.py               # YoY risk diffing (new, removed, materially_modified, unchanged)
  management_claims.py                 # Forward-looking & strategic claim extractor from Item 7 MD&A
  claim_validation.py                  # Links MD&A claims to subsequent realized canonical financials
  report.py                            # Company-level and universe-level intelligence summaries

src/text_intelligence/
  ingest_filing_text.py                # SEC EDGAR submissions resolver + primary HTML downloader
  build_filing_corpus.py               # Parses cached filings -> filing_corpus.parquet & metadata CSV
  build_sentiment_analysis.py          # Runs LM + FinBERT -> paragraph, timeline, comparison outputs
  build_guidance_database.py           # Runs guidance extraction + timeline outputs
  build_risk_factor_analysis.py        # Runs Item 1A extraction + YoY change + category timeline
  build_management_claim_analysis.py   # Runs claim extraction + Phase 7 outcome validation
  build_text_intelligence.py           # Master end-to-end Phase 8 orchestrator + report generator
  validate_text_intelligence.py        # Builds 100-row manual validation dataset + data quality checks
```

---

## 3. Data Flow & Output Contracts

```mermaid
flowchart LR
  SEC["SEC EDGAR (10-K / 10-Q HTML)"] --> Ingest["ingest_filing_text.py"]
  Ingest --> Cache["data/raw/sec/filings/"]
  Cache --> Corpus["build_filing_corpus.py"]
  Corpus --> P1["filing_corpus.parquet & filing_metadata.csv"]
  P1 --> Sent["build_sentiment_analysis.py"]
  P1 --> Guid["build_guidance_database.py"]
  P1 --> Risk["build_risk_factor_analysis.py"]
  P1 --> Claim["build_management_claim_analysis.py"]
  P7["Phases 1-7 raw_canonical_panel.csv"] --> Claim
  Sent --> Report["build_text_intelligence.py"]
  Guid --> Report
  Risk --> Report
  Claim --> Report
  Report --> Val["validate_text_intelligence.py"]
```

### Primary Output Artifacts (`data/processed/text_intelligence/`)
- `filing_corpus.parquet` & `filing_metadata.csv`
- `sentiment_paragraph_level.parquet`, `sentiment_company_timeline.csv`, `sentiment_method_comparison.csv`
- `guidance_extractions.parquet`, `guidance_timeline.csv`
- `risk_factor_database.parquet`, `risk_factor_changes.csv`, `risk_category_timeline.csv`
- `management_claims.parquet`, `claim_outcome_validation.csv`
- `text_intelligence_summary.csv`, `data_quality_report.csv`
- `manual_validation_dataset.csv`, `validation_metrics.json`
- `reports/{TICKER}_text_intelligence.md` & `reports/UNIVERSE_TEXT_INTELLIGENCE_SUMMARY.md`
