"""Build Phase 8 guidance extraction and timeline datasets."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.text_intelligence.common import ensure_dir, load_text_intelligence_config
from erp_core.text_intelligence.guidance_extraction import extract_guidance_from_corpus
from erp_core.text_intelligence.guidance_timeline import build_guidance_timeline


def build_guidance(config_path: str | Path = "config/text_intelligence.yaml") -> None:
    """Extract guidance items and build revision timelines from filing_corpus.parquet."""
    cfg = load_text_intelligence_config(config_path)
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    corpus_path = out_dir / "filing_corpus.parquet"
    if not corpus_path.exists():
        raise FileNotFoundError(f"Filing corpus not found: {corpus_path}")

    corpus_df = pd.read_parquet(corpus_path)
    min_conf = float(cfg.get("guidance", {}).get("min_confidence", 0.45))

    guid_df = extract_guidance_from_corpus(corpus_df, min_confidence=min_conf)
    timeline_df = build_guidance_timeline(guid_df)

    guid_df.to_parquet(out_dir / "guidance_extractions.parquet", index=False)
    timeline_df.to_csv(out_dir / "guidance_timeline.csv", index=False)
    print(f"[build_guidance_database] Extracted {len(guid_df)} guidance items -> {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 8 guidance database.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    args = parser.parse_args()
    build_guidance(args.config)


if __name__ == "__main__":
    main()
