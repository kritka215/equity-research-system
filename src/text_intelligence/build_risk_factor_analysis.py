"""Build Phase 8 risk factor database, YoY change log, and category timelines."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.text_intelligence.common import ensure_dir, load_text_intelligence_config
from erp_core.text_intelligence.risk_factor_changes import (
    build_risk_category_timeline,
    compute_yoy_risk_changes,
)
from erp_core.text_intelligence.risk_factor_extraction import extract_risk_factors


def build_risk_analysis(config_path: str | Path = "config/text_intelligence.yaml") -> None:
    """Extract Item 1A risks and compute YoY changes from filing_corpus.parquet."""
    cfg = load_text_intelligence_config(config_path)
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    corpus_path = out_dir / "filing_corpus.parquet"
    if not corpus_path.exists():
        raise FileNotFoundError(f"Filing corpus not found: {corpus_path}")

    corpus_df = pd.read_parquet(corpus_path)
    rf_cfg = cfg.get("risk_factors", {})
    unchanged_thr = float(rf_cfg.get("similarity_threshold_unchanged", 0.85))
    modified_thr = float(rf_cfg.get("similarity_threshold_materially_modified", 0.35))

    risk_df = extract_risk_factors(corpus_df)
    changes_df = compute_yoy_risk_changes(
        risk_df,
        unchanged_threshold=unchanged_thr,
        modified_threshold=modified_thr,
    )
    timeline_df = build_risk_category_timeline(risk_df)

    risk_df.to_parquet(out_dir / "risk_factor_database.parquet", index=False)
    changes_df.to_csv(out_dir / "risk_factor_changes.csv", index=False)
    timeline_df.to_csv(out_dir / "risk_category_timeline.csv", index=False)
    print(
        f"[build_risk_factor_analysis] Extracted {len(risk_df)} risk blocks, "
        f"{len(changes_df)} YoY change rows -> {out_dir}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 8 risk factor analysis.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    args = parser.parse_args()
    build_risk_analysis(args.config)


if __name__ == "__main__":
    main()
