"""Canonical dataset schemas and validation helpers for Phase 8."""

from __future__ import annotations

import pandas as pd

FILING_METADATA_COLUMNS = [
    "doc_id",
    "ticker",
    "company_name",
    "cik",
    "sector",
    "form_type",
    "accession_number",
    "filing_date",
    "period_end",
    "fiscal_year",
    "primary_document",
    "source_url",
    "local_path",
    "sections_extracted",
    "total_paragraphs",
    "total_words",
    "parse_status",
]

FILING_CORPUS_COLUMNS = [
    "paragraph_id",
    "doc_id",
    "ticker",
    "sector",
    "form_type",
    "accession_number",
    "filing_date",
    "period_end",
    "fiscal_year",
    "section_code",
    "section_name",
    "paragraph_index",
    "text",
    "word_count",
    "char_count",
]

SENTIMENT_PARAGRAPH_COLUMNS = [
    "paragraph_id",
    "doc_id",
    "ticker",
    "sector",
    "form_type",
    "filing_date",
    "period_end",
    "fiscal_year",
    "section_code",
    "word_count",
    "lm_negative_count",
    "lm_positive_count",
    "lm_uncertainty_count",
    "lm_litigious_count",
    "lm_strong_modal_count",
    "lm_weak_modal_count",
    "lm_constraining_count",
    "lm_net_tone",
    "lm_uncertainty_ratio",
    "lm_litigious_ratio",
    "lm_modal_balance",
    "finbert_positive",
    "finbert_negative",
    "finbert_neutral",
    "finbert_net_score",
    "finbert_status",
]


def validate_required_columns(df: pd.DataFrame, required: list[str], dataset_name: str) -> None:
    """Raise ValueError if any required column is missing from DataFrame."""
    missing = [col for col in required if col not in df.columns]
    if missing:
        raise ValueError(f"{dataset_name} missing required columns: {missing}")
