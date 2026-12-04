"""Unified sentiment scoring, company timelines, and method comparison."""

from __future__ import annotations

import pandas as pd

from erp_core.text_intelligence.finbert import FinBertScorer
from erp_core.text_intelligence.loughran_mcdonald import LoughranMcDonaldScorer
from erp_core.text_intelligence.schemas import SENTIMENT_PARAGRAPH_COLUMNS, validate_required_columns


def score_corpus_sentiment(
    corpus_df: pd.DataFrame,
    lm_scorer: LoughranMcDonaldScorer,
    finbert_scorer: FinBertScorer | None = None,
) -> pd.DataFrame:
    """Compute paragraph-level Loughran-McDonald and FinBERT sentiment metrics."""
    if corpus_df.empty:
        return pd.DataFrame(columns=SENTIMENT_PARAGRAPH_COLUMNS)

    texts = corpus_df["text"].fillna("").astype(str).tolist()
    lm_rows = [lm_scorer.score_text(t) for t in texts]

    if finbert_scorer is not None:
        fb_rows = finbert_scorer.score_batch(texts)
    else:
        fb_scorer = FinBertScorer(enabled=False)
        fb_rows = fb_scorer.score_batch(texts)

    out = corpus_df[
        [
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
        ]
    ].copy()

    out["lm_negative_count"] = [r.negative_count for r in lm_rows]
    out["lm_positive_count"] = [r.positive_count for r in lm_rows]
    out["lm_uncertainty_count"] = [r.uncertainty_count for r in lm_rows]
    out["lm_litigious_count"] = [r.litigious_count for r in lm_rows]
    out["lm_strong_modal_count"] = [r.strong_modal_count for r in lm_rows]
    out["lm_weak_modal_count"] = [r.weak_modal_count for r in lm_rows]
    out["lm_constraining_count"] = [r.constraining_count for r in lm_rows]
    out["lm_net_tone"] = [r.net_tone for r in lm_rows]
    out["lm_uncertainty_ratio"] = [r.uncertainty_ratio for r in lm_rows]
    out["lm_litigious_ratio"] = [r.litigious_ratio for r in lm_rows]
    out["lm_modal_balance"] = [r.modal_balance for r in lm_rows]

    out["finbert_positive"] = [r.positive for r in fb_rows]
    out["finbert_negative"] = [r.negative for r in fb_rows]
    out["finbert_neutral"] = [r.neutral for r in fb_rows]
    out["finbert_net_score"] = [r.net_score for r in fb_rows]
    out["finbert_status"] = [r.status for r in fb_rows]

    validate_required_columns(out, SENTIMENT_PARAGRAPH_COLUMNS, "sentiment_paragraph_level")
    return out


def build_sentiment_timeline(paragraph_sentiment_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate paragraph sentiment to section-level and filing-level timelines with period deltas."""
    if paragraph_sentiment_df.empty:
        return pd.DataFrame()

    grp_cols = [
        "ticker",
        "sector",
        "doc_id",
        "form_type",
        "filing_date",
        "period_end",
        "fiscal_year",
        "section_code",
    ]
    agg = (
        paragraph_sentiment_df.groupby(grp_cols, dropna=False, as_index=False)
        .agg(
            paragraph_count=("paragraph_id", "count"),
            total_words=("word_count", "sum"),
            lm_negative_count=("lm_negative_count", "sum"),
            lm_positive_count=("lm_positive_count", "sum"),
            lm_uncertainty_count=("lm_uncertainty_count", "sum"),
            lm_litigious_count=("lm_litigious_count", "sum"),
            lm_strong_modal_count=("lm_strong_modal_count", "sum"),
            lm_weak_modal_count=("lm_weak_modal_count", "sum"),
            lm_constraining_count=("lm_constraining_count", "sum"),
            finbert_net_score=("finbert_net_score", "mean"),
        )
    )

    denom = agg["total_words"].clip(lower=1)
    agg["lm_net_tone"] = (agg["lm_positive_count"] - agg["lm_negative_count"]) / denom
    agg["lm_uncertainty_ratio"] = agg["lm_uncertainty_count"] / denom
    agg["lm_litigious_ratio"] = agg["lm_litigious_count"] / denom
    agg["lm_modal_balance"] = (agg["lm_strong_modal_count"] - agg["lm_weak_modal_count"]) / denom

    agg = agg.sort_values(["ticker", "form_type", "section_code", "period_end", "filing_date"]).reset_index(
        drop=True
    )
    agg["lm_net_tone_delta"] = agg.groupby(["ticker", "form_type", "section_code"])["lm_net_tone"].diff()
    agg["lm_uncertainty_delta"] = agg.groupby(["ticker", "form_type", "section_code"])[
        "lm_uncertainty_ratio"
    ].diff()
    return agg


def build_sentiment_method_comparison(paragraph_sentiment_df: pd.DataFrame) -> pd.DataFrame:
    """Compare Loughran-McDonald and FinBERT coverage and correlation per ticker/form."""
    if paragraph_sentiment_df.empty:
        return pd.DataFrame()

    rows = []
    for (ticker, form_type), grp in paragraph_sentiment_df.groupby(["ticker", "form_type"], dropna=False):
        fb_valid = grp["finbert_net_score"].dropna()
        corr = (
            float(grp["lm_net_tone"].corr(grp["finbert_net_score"]))
            if len(fb_valid) >= 3
            else float("nan")
        )
        rows.append(
            {
                "ticker": ticker,
                "form_type": form_type,
                "paragraph_count": int(len(grp)),
                "lm_mean_net_tone": float(grp["lm_net_tone"].mean()),
                "lm_std_net_tone": float(grp["lm_net_tone"].std(ddof=0)),
                "finbert_available_count": int(len(fb_valid)),
                "finbert_status": str(grp["finbert_status"].iloc[0]),
                "finbert_mean_net_score": float(fb_valid.mean()) if len(fb_valid) > 0 else float("nan"),
                "lm_finbert_pearson_r": corr,
            }
        )
    return pd.DataFrame(rows)
