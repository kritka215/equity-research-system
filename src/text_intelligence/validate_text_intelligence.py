"""Build 100-observation manual validation dataset (pending human annotation) and validation metrics JSON."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pandas as pd

from erp_core.text_intelligence.common import ensure_dir, load_text_intelligence_config


def build_validation_artifacts(config_path: str | Path = "config/text_intelligence.yaml") -> None:
    """Create stratified manual_validation_dataset.csv (~100 real rows) and validation_metrics.json."""
    cfg = load_text_intelligence_config(config_path)
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    val_cfg = cfg.get("validation", {})
    seed = int(val_cfg.get("random_seed", 42))
    weights = val_cfg.get(
        "strata_weights",
        {"sentiment": 30, "guidance": 25, "risk_changes": 25, "management_claims": 20},
    )

    sent_df = pd.read_parquet(out_dir / "sentiment_paragraph_level.parquet")
    corpus_df = pd.read_parquet(out_dir / "filing_corpus.parquet")[["paragraph_id", "text"]]
    guid_df = pd.read_parquet(out_dir / "guidance_extractions.parquet")
    rchg_df = pd.read_csv(out_dir / "risk_factor_changes.csv")
    claims_df = pd.read_csv(out_dir / "claim_outcome_validation.csv")
    dq_df = pd.read_csv(out_dir / "data_quality_report.csv")

    samples: list[dict[str, Any]] = []

    # 1. Sentiment stratum
    if not sent_df.empty:
        sent_merged = sent_df.merge(corpus_df, on="paragraph_id", how="left")
        n_s = min(int(weights.get("sentiment", 30)), len(sent_merged))
        for _, r in sent_merged.sample(n=n_s, random_state=seed).iterrows():
            samples.append(
                {
                    "sample_id": f"sent_{r['paragraph_id']}",
                    "task_stratum": "sentiment",
                    "ticker": r["ticker"],
                    "form_type": r["form_type"],
                    "period_end": r["period_end"],
                    "filing_date": r["filing_date"],
                    "section_code": r["section_code"],
                    "model_prediction": f"lm_net_tone={r['lm_net_tone']:.4f}",
                    "text_excerpt": str(r["text"])[:600],
                    "human_label": "pending_human_annotation",
                    "annotator_notes": "",
                }
            )

    # 2. Guidance stratum
    if not guid_df.empty:
        n_g = min(int(weights.get("guidance", 25)), len(guid_df))
        for _, r in guid_df.sample(n=n_g, random_state=seed).iterrows():
            samples.append(
                {
                    "sample_id": f"guid_{r['guidance_id']}",
                    "task_stratum": "guidance",
                    "ticker": r["ticker"],
                    "form_type": r["form_type"],
                    "period_end": r["period_end"],
                    "filing_date": r["filing_date"],
                    "section_code": r["section_code"],
                    "model_prediction": f"{r['metric']}|{r['guidance_type']}|mid={r['midpoint_value']}|dir={r['direction']}",
                    "text_excerpt": str(r["sentence_text"])[:600],
                    "human_label": "pending_human_annotation",
                    "annotator_notes": "",
                }
            )

    # 3. Risk changes stratum
    if not rchg_df.empty:
        n_r = min(int(weights.get("risk_changes", 25)), len(rchg_df))
        for idx, r in rchg_df.sample(n=n_r, random_state=seed).iterrows():
            samples.append(
                {
                    "sample_id": f"risk_{r['risk_id']}_{idx}",
                    "task_stratum": "risk_changes",
                    "ticker": r["ticker"],
                    "form_type": "10-K",
                    "period_end": r["current_period_end"],
                    "filing_date": r["current_filing_date"],
                    "section_code": "Item 1A",
                    "model_prediction": f"{r['change_type']}|{r['risk_category']}|sim={r['similarity_score']}",
                    "text_excerpt": str(r["risk_title"])[:600],
                    "human_label": "pending_human_annotation",
                    "annotator_notes": "",
                }
            )

    # 4. Management claims stratum
    if not claims_df.empty:
        n_c = min(int(weights.get("management_claims", 20)), len(claims_df))
        for _, r in claims_df.sample(n=n_c, random_state=seed).iterrows():
            samples.append(
                {
                    "sample_id": f"claim_{r['claim_id']}",
                    "task_stratum": "management_claims",
                    "ticker": r["ticker"],
                    "form_type": r["form_type"],
                    "period_end": r["period_end"],
                    "filing_date": r["filing_date"],
                    "section_code": r["section_code"],
                    "model_prediction": f"{r['claim_type']}|exp={r['expected_direction']}|val={r['validation_status']}",
                    "text_excerpt": str(r["claim_text"])[:600],
                    "human_label": "pending_human_annotation",
                    "annotator_notes": "",
                }
            )

    val_df = pd.DataFrame(samples)
    val_df.to_csv(out_dir / "manual_validation_dataset.csv", index=False)

    metrics = {
        "manual_validation_sample_count": int(len(val_df)),
        "human_annotation_status": "pending_human_annotation",
        "strata_counts": val_df["task_stratum"].value_counts().to_dict() if not val_df.empty else {},
        "automated_data_quality_checks": dq_df.to_dict("records"),
        "corpus_stats": {
            "paragraphs_scored": int(len(sent_df)),
            "guidance_extracted": int(len(guid_df)),
            "risk_yoy_changes": int(len(rchg_df)),
            "management_claims": int(len(claims_df)),
        },
        "finbert_status": (
            str(sent_df["finbert_status"].iloc[0])
            if not sent_df.empty and "finbert_status" in sent_df.columns
            else "unavailable"
        ),
    }
    (out_dir / "validation_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    print(
        f"[validate_text_intelligence] Wrote {len(val_df)} manual validation samples "
        f"(pending_human_annotation) and validation_metrics.json -> {out_dir}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 8 validation dataset and metrics.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    args = parser.parse_args()
    build_validation_artifacts(args.config)


if __name__ == "__main__":
    main()
