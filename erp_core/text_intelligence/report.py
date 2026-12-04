"""Company-level and universe-level Phase 8 text intelligence reports and data quality checks."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from erp_core.text_intelligence.common import ensure_dir


def build_text_intelligence_summary(
    meta_df: pd.DataFrame,
    sent_timeline_df: pd.DataFrame,
    guidance_df: pd.DataFrame,
    risk_df: pd.DataFrame,
    risk_changes_df: pd.DataFrame,
    claims_val_df: pd.DataFrame,
) -> pd.DataFrame:
    """Create one-row-per-ticker summary across all Phase 8 analytical engines."""
    tickers = sorted(meta_df["ticker"].dropna().unique().tolist())
    rows: list[dict[str, Any]] = []

    for ticker in tickers:
        t_meta = meta_df[meta_df["ticker"] == ticker]
        t_sent = sent_timeline_df[sent_timeline_df["ticker"] == ticker] if not sent_timeline_df.empty else pd.DataFrame()
        t_guid = guidance_df[guidance_df["ticker"] == ticker] if not guidance_df.empty else pd.DataFrame()
        t_risk = risk_df[risk_df["ticker"] == ticker] if not risk_df.empty else pd.DataFrame()
        t_rchg = risk_changes_df[risk_changes_df["ticker"] == ticker] if not risk_changes_df.empty else pd.DataFrame()
        t_clm = claims_val_df[claims_val_df["ticker"] == ticker] if not claims_val_df.empty else pd.DataFrame()

        mda_10k = t_sent[(t_sent["form_type"] == "10-K") & (t_sent["section_code"] == "Item 7")].sort_values(
            "period_end"
        )
        latest_mda_tone = float(mda_10k.iloc[-1]["lm_net_tone"]) if not mda_10k.empty else np.nan
        latest_mda_delta = float(mda_10k.iloc[-1]["lm_net_tone_delta"]) if not mda_10k.empty else np.nan

        quant_guid = int(t_guid["guidance_type"].str.startswith("quantitative").sum()) if not t_guid.empty else 0
        total_guid = int(len(t_guid))

        new_risks = int((t_rchg["change_type"] == "new_risk").sum()) if not t_rchg.empty else 0
        mod_risks = int((t_rchg["change_type"] == "materially_modified").sum()) if not t_rchg.empty else 0
        rem_risks = int((t_rchg["change_type"] == "removed_risk").sum()) if not t_rchg.empty else 0

        supported = int(t_clm["validation_status"].isin(["supported", "partially_supported"]).sum()) if not t_clm.empty else 0
        contradicted = int((t_clm["validation_status"] == "contradicted").sum()) if not t_clm.empty else 0
        pending = int((t_clm["validation_status"] == "pending_future_period").sum()) if not t_clm.empty else 0

        rows.append(
            {
                "ticker": ticker,
                "sector": str(t_meta["sector"].iloc[0]),
                "filings_parsed": int((t_meta["parse_status"] == "parsed").sum()),
                "filings_total": int(len(t_meta)),
                "total_paragraphs": int(t_meta["total_paragraphs"].sum()),
                "total_words": int(t_meta["total_words"].sum()),
                "latest_10k_mda_lm_tone": latest_mda_tone,
                "latest_10k_mda_tone_yoy_delta": latest_mda_delta,
                "guidance_items_total": total_guid,
                "guidance_quantitative_count": quant_guid,
                "risk_blocks_total": int(len(t_risk)),
                "yoy_new_risks": new_risks,
                "yoy_modified_risks": mod_risks,
                "yoy_removed_risks": rem_risks,
                "claims_total": int(len(t_clm)),
                "claims_supported": supported,
                "claims_contradicted": contradicted,
                "claims_pending_future": pending,
            }
        )

    return pd.DataFrame(rows)


def build_data_quality_report(
    meta_df: pd.DataFrame,
    para_sent_df: pd.DataFrame,
    claims_val_df: pd.DataFrame,
) -> pd.DataFrame:
    """Compute Phase 8 coverage, parsing, FinBERT status, and point-in-time checks."""
    checks: list[dict[str, Any]] = []

    parsed_count = int((meta_df["parse_status"] == "parsed").sum()) if not meta_df.empty else 0
    total_filings = int(len(meta_df))
    checks.append(
        {
            "check_name": "filing_parse_coverage",
            "metric_value": f"{parsed_count}/{total_filings}",
            "status": "PASS" if parsed_count > 0 else "FAIL",
            "notes": "SEC 10-K/10-Q filings with at least one extracted analytical section",
        }
    )

    fb_status = (
        str(para_sent_df["finbert_status"].iloc[0])
        if not para_sent_df.empty and "finbert_status" in para_sent_df.columns
        else "unknown"
    )
    checks.append(
        {
            "check_name": "finbert_execution_status",
            "metric_value": fb_status,
            "status": "INFO" if fb_status != "available" else "PASS",
            "notes": "Explicitly marked unavailable when torch/transformers/weights are absent; never fabricated",
        }
    )

    if not meta_df.empty:
        pit_ok = bool((meta_df["filing_date"].astype(str) >= meta_df["period_end"].astype(str)).all())
    else:
        pit_ok = True
    checks.append(
        {
            "check_name": "filing_date_ge_period_end",
            "metric_value": str(pit_ok),
            "status": "PASS" if pit_ok else "WARN",
            "notes": "Verifies SEC filing_date is on or after fiscal period_end",
        }
    )

    if not claims_val_df.empty:
        evaluated = claims_val_df[claims_val_df["outcome_period_end"].notna()]
        strictly_future = bool(
            (evaluated["outcome_period_end"].astype(str) > evaluated["period_end"].astype(str)).all()
        )
    else:
        strictly_future = True
    checks.append(
        {
            "check_name": "claim_outcome_point_in_time",
            "metric_value": str(strictly_future),
            "status": "PASS" if strictly_future else "FAIL",
            "notes": "Ensures claim validation only uses outcome periods strictly after claim period_end",
        }
    )

    return pd.DataFrame(checks)


def write_markdown_reports(
    summary_df: pd.DataFrame,
    meta_df: pd.DataFrame,
    risk_changes_df: pd.DataFrame,
    guidance_df: pd.DataFrame,
    claims_val_df: pd.DataFrame,
    reports_dir: str | Path,
) -> None:
    """Write per-company and universe-level markdown text intelligence reports."""
    rdir = ensure_dir(reports_dir)

    for _, row in summary_df.iterrows():
        ticker = row["ticker"]
        t_meta = meta_df[meta_df["ticker"] == ticker].sort_values("filing_date", ascending=False)
        t_rchg = (
            risk_changes_df[
                (risk_changes_df["ticker"] == ticker) & (risk_changes_df["change_type"] == "new_risk")
            ].head(5)
            if not risk_changes_df.empty
            else pd.DataFrame()
        )
        t_guid = guidance_df[guidance_df["ticker"] == ticker].head(5) if not guidance_df.empty else pd.DataFrame()

        lines = [
            f"# {ticker} — Phase 8 Text Intelligence Report",
            "",
            f"- **Sector:** {row['sector']}",
            f"- **Filings Parsed:** {row['filings_parsed']} / {row['filings_total']}",
            f"- **Total Paragraphs / Words:** {row['total_paragraphs']:,} / {row['total_words']:,}",
            f"- **Latest 10-K MD&A LM Net Tone:** {row['latest_10k_mda_lm_tone']:.4f}"
            if pd.notna(row["latest_10k_mda_lm_tone"])
            else "- **Latest 10-K MD&A LM Net Tone:** N/A",
            f"- **Guidance Items Extracted:** {row['guidance_items_total']} ({row['guidance_quantitative_count']} quantitative)",
            f"- **YoY Risk Changes:** {row['yoy_new_risks']} new, {row['yoy_modified_risks']} modified, {row['yoy_removed_risks']} removed",
            f"- **Management Claims Validated:** {row['claims_supported']} supported/partial, {row['claims_contradicted']} contradicted, {row['claims_pending_future']} pending future period",
            "",
            "## Parsed Filings",
            "",
            "| Form | Period End | Filing Date | Sections | Paragraphs |",
            "|---|---|---|---|---|",
        ]
        for _, m in t_meta.iterrows():
            lines.append(
                f"| {m['form_type']} | {m['period_end']} | {m['filing_date']} | {m['sections_extracted']} | {m['total_paragraphs']} |"
            )

        if not t_guid.empty:
            lines.extend(["", "## Sample Extracted Guidance", ""])
            for _, g in t_guid.iterrows():
                lines.append(
                    f"- **[{g['form_type']} {g['period_end']}] {g['metric']} ({g['target_horizon']}, {g['guidance_type']}):** {g['sentence_text'][:220]}"
                )

        if not t_rchg.empty:
            lines.extend(["", "## Sample Newly Added YoY Risk Factors", ""])
            for _, rc in t_rchg.iterrows():
                lines.append(f"- **[{rc['current_period_end']}] {rc['risk_category']}:** {rc['risk_title']}")

        (rdir / f"{ticker}_text_intelligence.md").write_text("\n".join(lines), encoding="utf-8")

    # Universe summary markdown
    ulines = [
        "# Universe Text Intelligence Summary (Phase 8)",
        "",
        "| Ticker | Sector | Filings | Paragraphs | Latest 10-K MD&A Tone | Guidance | New Risks | Claims (Conf/Contr/Pend) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for _, row in summary_df.iterrows():
        tone_str = f"{row['latest_10k_mda_lm_tone']:.4f}" if pd.notna(row["latest_10k_mda_lm_tone"]) else "N/A"
        ulines.append(
            f"| {row['ticker']} | {row['sector']} | {row['filings_parsed']}/{row['filings_total']} | "
            f"{row['total_paragraphs']:,} | {tone_str} | {row['guidance_items_total']} | "
            f"{row['yoy_new_risks']} | {row['claims_supported']}/{row['claims_contradicted']}/{row['claims_pending_future']} |"
        )
    (rdir / "UNIVERSE_TEXT_INTELLIGENCE_SUMMARY.md").write_text("\n".join(ulines), encoding="utf-8")
