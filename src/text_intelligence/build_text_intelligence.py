"""Master end-to-end Phase 8 NLP & Text Intelligence pipeline orchestrator."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.text_intelligence.common import ensure_dir, load_text_intelligence_config
from erp_core.text_intelligence.report import (
    build_data_quality_report,
    build_text_intelligence_summary,
    write_markdown_reports,
)
from src.text_intelligence.build_filing_corpus import build_corpus
from src.text_intelligence.build_guidance_database import build_guidance
from src.text_intelligence.build_management_claim_analysis import build_claims
from src.text_intelligence.build_risk_factor_analysis import build_risk_analysis
from src.text_intelligence.build_sentiment_analysis import build_sentiment
from src.text_intelligence.ingest_filing_text import ingest_filings
from src.text_intelligence.validate_text_intelligence import build_validation_artifacts


def run_phase8_pipeline(
    config_path: str | Path = "config/text_intelligence.yaml",
    run_ingest: bool = False,
) -> None:
    """Execute the full Phase 8 text intelligence pipeline."""
    cfg = load_text_intelligence_config(config_path)
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    reports_dir = ensure_dir(cfg.get("outputs", {}).get("reports_dir", out_dir / "reports"))

    if run_ingest:
        ingest_filings(config_path)

    build_corpus(config_path)
    build_sentiment(config_path)
    build_guidance(config_path)
    build_risk_analysis(config_path)
    build_claims(config_path)

    meta_df = pd.read_csv(out_dir / "filing_metadata.csv")
    para_sent_df = pd.read_parquet(out_dir / "sentiment_paragraph_level.parquet")
    sent_timeline_df = pd.read_csv(out_dir / "sentiment_company_timeline.csv")
    guidance_df = pd.read_parquet(out_dir / "guidance_extractions.parquet")
    risk_df = pd.read_parquet(out_dir / "risk_factor_database.parquet")
    risk_changes_df = pd.read_csv(out_dir / "risk_factor_changes.csv")
    claims_val_df = pd.read_csv(out_dir / "claim_outcome_validation.csv")

    summary_df = build_text_intelligence_summary(
        meta_df, sent_timeline_df, guidance_df, risk_df, risk_changes_df, claims_val_df
    )
    dq_df = build_data_quality_report(meta_df, para_sent_df, claims_val_df)

    summary_df.to_csv(out_dir / "text_intelligence_summary.csv", index=False)
    dq_df.to_csv(out_dir / "data_quality_report.csv", index=False)

    write_markdown_reports(
        summary_df, meta_df, risk_changes_df, guidance_df, claims_val_df, reports_dir
    )
    build_validation_artifacts(config_path)
    print(f"[build_text_intelligence] Phase 8 complete. Outputs in {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full Phase 8 NLP & Text Intelligence pipeline.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    parser.add_argument("--ingest", action="store_true", help="Also run SEC EDGAR ingestion first.")
    args = parser.parse_args()
    run_phase8_pipeline(args.config, run_ingest=args.ingest)


if __name__ == "__main__":
    main()
