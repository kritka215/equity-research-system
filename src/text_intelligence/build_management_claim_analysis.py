"""Build Phase 8 management claims and outcome validation datasets."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.text_intelligence.claim_validation import validate_claims_against_outcomes
from erp_core.text_intelligence.common import ensure_dir, load_text_intelligence_config
from erp_core.text_intelligence.management_claims import extract_management_claims


def build_claims(config_path: str | Path = "config/text_intelligence.yaml") -> None:
    """Extract MD&A claims and validate them against subsequent Phase 7 canonical financials."""
    cfg = load_text_intelligence_config(config_path)
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    corpus_path = out_dir / "filing_corpus.parquet"
    if not corpus_path.exists():
        raise FileNotFoundError(f"Filing corpus not found: {corpus_path}")

    panel_path = Path(
        cfg.get("management_claims", {})
        .get("validation_sources", {})
        .get("canonical_panel_path", "data/processed/forensics/universe/raw_canonical_panel.csv")
    )
    if not panel_path.exists():
        raise FileNotFoundError(f"Canonical panel not found: {panel_path}")

    corpus_df = pd.read_parquet(corpus_path)
    panel_df = pd.read_csv(panel_path)

    claims_df = extract_management_claims(corpus_df)
    validated_df = validate_claims_against_outcomes(claims_df, panel_df)

    claims_df.to_parquet(out_dir / "management_claims.parquet", index=False)
    validated_df.to_csv(out_dir / "claim_outcome_validation.csv", index=False)
    print(
        f"[build_management_claim_analysis] Extracted {len(claims_df)} claims, "
        f"validated {len(validated_df)} rows -> {out_dir}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 8 management claims analysis.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    args = parser.parse_args()
    build_claims(args.config)


if __name__ == "__main__":
    main()
