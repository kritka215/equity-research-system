# Phase 8 — Sentiment Analysis Engine

## 1. Loughran-McDonald Lexicon Scoring
- **Dictionary:** Official University of Notre Dame SRAF `Loughran-McDonald_MasterDictionary_1993-2025.csv` stored in `data/external/loughran_mcdonald/`.
- **Categories:** `Negative`, `Positive`, `Uncertainty`, `Litigious`, `Strong_Modal`, `Weak_Modal`, `Constraining`.
- **Negation Handling:** Any `Positive` token preceded within a 3-token window by a negation cue (`no`, `not`, `never`, `without`, `cannot`, etc.) is flipped to `Negative`.
- **Normalized Ratios:**
  - `lm_net_tone = (positive - negative) / word_count`
  - `lm_uncertainty_ratio = uncertainty / word_count`
  - `lm_litigious_ratio = litigious / word_count`
  - `lm_modal_balance = (strong_modal - weak_modal) / word_count`

## 2. FinBERT (`ProsusAI/finbert`) Honest Availability Policy
- `erp_core/text_intelligence/finbert.py` checks for `torch`, `transformers`, and local `ProsusAI/finbert` weights.
- In environments without PyTorch/Transformers (including the current Python 3.14 `.venv`), `finbert_status` is explicitly recorded as `unavailable_dependency` and FinBERT probability columns remain `NaN`. No FinBERT outputs are ever simulated or fabricated.
