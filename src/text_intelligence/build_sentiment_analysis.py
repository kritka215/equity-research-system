"""Build Phase 8 sentiment outputs from filing_corpus.parquet."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.text_intelligence.common import ensure_dir, load_text_intelligence_config
from erp_core.text_intelligence.finbert import FinBertScorer
from erp_core.text_intelligence.loughran_mcdonald import LoughranMcDonaldScorer
from erp_core.text_intelligence.sentiment import (
    build_sentiment_method_comparison,
    build_sentiment_timeline,
    score_corpus_sentiment,
)


def build_sentiment(config_path: str | Path = "config/text_intelligence.yaml") -> None:
    """Run Loughran-McDonald and FinBERT sentiment analysis on the Phase 8 corpus."""
    cfg = load_text_intelligence_config(config_path)
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    corpus_path = out_dir / "filing_corpus.parquet"
    if not corpus_path.exists():
        raise FileNotFoundError(f"Filing corpus not found: {corpus_path}")

    corpus_df = pd.read_parquet(corpus_path)

    sent_cfg = cfg.get("sentiment", {})
    lm_cfg = sent_cfg.get("loughran_mcdonald", {})
    fb_cfg = sent_cfg.get("finbert", {})

    lm_scorer = LoughranMcDonaldScorer(
        dictionary_path=lm_cfg.get(
            "dictionary_path",
            "data/external/loughran_mcdonald/Loughran-McDonald_MasterDictionary_1993-2025.csv",
        ),
        negation_window=int(lm_cfg.get("negation_window", 3)),
    )
    fb_scorer = FinBertScorer(
        model_name=fb_cfg.get("model_name", "ProsusAI/finbert"),
        enabled=bool(fb_cfg.get("enabled", True)),
        max_tokens=int(fb_cfg.get("max_tokens", 512)),
    )

    para_df = score_corpus_sentiment(corpus_df, lm_scorer, fb_scorer)
    timeline_df = build_sentiment_timeline(para_df)
    comp_df = build_sentiment_method_comparison(para_df)

    para_df.to_parquet(out_dir / "sentiment_paragraph_level.parquet", index=False)
    timeline_df.to_csv(out_dir / "sentiment_company_timeline.csv", index=False)
    comp_df.to_csv(out_dir / "sentiment_method_comparison.csv", index=False)

    print(
        f"[build_sentiment_analysis] Scored {len(para_df)} paragraphs; "
        f"finbert_status={fb_scorer.status}; wrote {len(timeline_df)} timeline rows."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 8 sentiment analysis outputs.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    args = parser.parse_args()
    build_sentiment(args.config)


if __name__ == "__main__":
    main()
