"""Stage 10E — Evidence-for-or-against registry, evaluation, and versioned thesis history."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from erp_core.integrated_research.common import make_stable_id, utc_timestamp
from erp_core.integrated_research.orchestration import ResearchContext


def build_evidence_registry(ctx: ResearchContext) -> pd.DataFrame:
    """Assemble structured evidence_registry.csv from Phase 1-8 outputs."""
    now = utc_timestamp()
    rows: list[dict[str, Any]] = []

    def _add(
        src_type: str,
        src_name: str,
        src_ref: str,
        pub_date: str,
        period: str,
        cat: str,
        text: str,
        norm_claim: str,
        prop_id: str,
        direction: str,
        materiality: str,
        reliability: str,
        val_status: str,
        rationale: str,
    ) -> None:
        eid = make_stable_id(ctx.ticker, src_type, src_ref, prop_id, norm_claim, prefix="EVD-")
        rows.append(
            {
                "evidence_id": eid,
                "ticker": ctx.ticker,
                "source_type": src_type,
                "source_name": src_name,
                "source_reference": src_ref,
                "publication_date": pub_date,
                "period_covered": period,
                "evidence_category": cat,
                "evidence_text": text[:400],
                "normalised_claim": norm_claim,
                "related_thesis_proposition": prop_id,
                "evidence_direction": direction,
                "materiality": materiality,
                "reliability": reliability,
                "validation_status": val_status,
                "evaluation_rationale": rationale,
                "created_at": now,
            }
        )

    # 1. Historical financial trends (FACT) — industrial or banking
    if len(ctx.history_df) >= 2:
        prev = ctx.history_df.iloc[-2]
        curr = ctx.history_df.iloc[-1]
        fy = str(curr.get("fiscal_year", "Latest"))
        fdate = str(curr.get("filing_date", curr.get("period_end", ctx.valuation_date)))
        r0 = prev.get("revenue") or prev.get("total_revenue") or prev.get("net_interest_income")
        r1 = curr.get("revenue") or curr.get("total_revenue") or curr.get("net_interest_income")
        metric_lbl = "Net Interest Income" if ctx.archetype == "banking" else "Revenue"
        if pd.notna(r0) and pd.notna(r1) and float(r0) > 0:
            g = float(r1) / float(r0) - 1.0
            dir_r = "supporting" if g > 0.03 else ("contradicting" if g < -0.02 else "neutral")
            _add(
                "FACT",
                "Historical Financials",
                f"{ctx.slug}/history",
                fdate,
                f"FY{fy}",
                "Financial performance",
                f"Reported {metric_lbl} changed {g:+.2%} YoY ({float(r0):,.1f} -> {float(r1):,.1f} {ctx.currency}M).",
                f"YoY {metric_lbl} growth = {g:+.2%}",
                "TH-GROWTH",
                dir_r,
                "high",
                "high",
                "observed_financial_result",
                f"Direct YoY comparison of audited {metric_lbl}.",
            )

        if ctx.archetype == "banking":
            ni0, ni1 = prev.get("net_income_common"), curr.get("net_income_common")
            ce0, ce1 = prev.get("common_equity"), curr.get("common_equity")
            if pd.notna(ni0) and pd.notna(ni1) and pd.notna(ce0) and pd.notna(ce1) and float(ce0) > 0 and float(ce1) > 0:
                roe0, roe1 = float(ni0) / float(ce0), float(ni1) / float(ce1)
                dir_roe = "supporting" if roe1 >= 0.14 else ("contradicting" if roe1 < 0.08 else "neutral")
                _add(
                    "FACT",
                    "Banking Performance",
                    f"{ctx.slug}/jpm_banking_history",
                    fdate,
                    f"FY{fy}",
                    "Financial performance",
                    f"Return on Common Equity moved from {roe0:.2%} to {roe1:.2%} ({roe1 - roe0:+.2%}).",
                    f"Banking ROE = {roe1:.2%}",
                    "TH-PROFITABILITY",
                    dir_roe,
                    "high",
                    "high",
                    "observed_financial_result",
                    "Direct YoY Return on Common Equity comparison vs banking cost of equity.",
                )
        else:
            oi0, oi1 = prev.get("operating_income"), curr.get("operating_income")
            if pd.notna(oi0) and pd.notna(oi1) and pd.notna(r0) and pd.notna(r1) and float(r0) > 0 and float(r1) > 0:
                m0, m1 = float(oi0) / float(r0), float(oi1) / float(r1)
                dm = m1 - m0
                dir_m = "supporting" if dm > 0.005 else ("contradicting" if dm < -0.005 else "neutral")
                _add(
                    "FACT",
                    "Historical Financials",
                    f"{ctx.slug}/canonical_annual_history",
                    fdate,
                    f"FY{fy}",
                    "Financial performance",
                    f"Operating margin moved from {m0:.2%} to {m1:.2%} ({dm:+.2%}).",
                    f"Operating margin delta = {dm:+.2%}",
                    "TH-PROFITABILITY",
                    dir_m,
                    "high",
                    "high",
                    "observed_financial_result",
                    "Direct YoY operating margin change.",
                )

    # 2. Forensic Accounting indicators (MODEL ESTIMATE / FACT)
    if not ctx.forensic_df.empty:
        f = ctx.forensic_df.iloc[-1]
        fy = str(f.get("fiscal_year", "Latest"))
        fdate = str(f.get("filing_date", ""))
        f_score = f.get("f_score_total")
        if pd.notna(f_score):
            fs = int(f_score)
            dir_f = "supporting" if fs >= 6 else ("contradicting" if fs <= 3 else "neutral")
            _add(
                "MODEL ESTIMATE",
                "Phase 7 Forensics",
                "forensic_panel.csv",
                fdate,
                f"FY{fy}",
                "Accounting and forensic indicators",
                f"Piotroski F-Score = {fs}/9; Beneish flag = {f.get('beneish_flag')}; Altman zone = {f.get('distress_zone')}.",
                f"Piotroski F-Score {fs}/9",
                "TH-HEALTH",
                dir_f,
                "high",
                "high",
                "validated_model_output",
                "Phase 7 forensic credibility assessment (not proof of fraud or distress).",
            )

    # 3. Phase 8 Management Claims & Outcome Validation
    if not ctx.nlp_claims_df.empty:
        for _, c in ctx.nlp_claims_df.head(8).iterrows():
            vst = str(c.get("validation_status", "requires_review"))
            if vst in ("supported", "partially_supported"):
                direction = "supporting"
            elif vst == "contradicted":
                direction = "contradicting"
            elif vst == "neutral":
                direction = "neutral"
            else:
                direction = "uncertain_requires_review"

            prop = "TH-GROWTH" if c.get("claim_type") in ("revenue_growth", "demand_outlook") else (
                "TH-PROFITABILITY" if c.get("claim_type") in ("margin_expansion", "cost_efficiency") else "TH-QUALITY"
            )
            _add(
                "MANAGEMENT GUIDANCE",
                "Phase 8 Claim Validation",
                f"SEC {c.get('form_type')} {c.get('accession_number', '')}",
                str(c.get("filing_date", "")),
                str(c.get("period_end", "")),
                "Management guidance",
                str(c.get("claim_text", "")),
                f"{c.get('claim_type')} ({c.get('expected_direction')}) -> {vst}",
                prop,
                direction,
                "medium",
                "medium" if vst in ("supported", "contradicted") else "low",
                vst,
                f"Phase 8 comparability-guarded claim status: {c.get('comparability_note', vst)}.",
            )

    # 4. Phase 8 New Risk Factors
    if not ctx.nlp_risk_changes_df.empty:
        new_r = ctx.nlp_risk_changes_df[ctx.nlp_risk_changes_df["change_type"] == "new_risk"].head(4)
        for _, r in new_r.iterrows():
            _add(
                "FACT",
                "Phase 8 Risk Factor Diff",
                f"10-K {r.get('current_doc_id', '')}",
                str(r.get("current_filing_date", "")),
                str(r.get("current_period_end", "")),
                "Regulatory and risk disclosures",
                str(r.get("risk_title", "")),
                f"New YoY risk in {r.get('risk_category')}",
                "TH-RISK",
                "contradicting",
                "medium",
                "high",
                "observed_filing_disclosure",
                "Newly added Item 1A risk factor relative to prior 10-K.",
            )

    ev_df = pd.DataFrame(rows)
    if not ev_df.empty:
        ev_df = ev_df.drop_duplicates(subset=["evidence_id"]).reset_index(drop=True)
    return ev_df


def evaluate_evidence_and_update_history(
    ticker: str,
    evidence_df: pd.DataFrame,
    thesis: dict[str, Any],
    history_path: Path,
) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    """Evaluate evidence balance and append an immutable version to thesis_history.json."""
    now = utc_timestamp()
    counts = (
        evidence_df["evidence_direction"].value_counts().to_dict()
        if not evidence_df.empty and "evidence_direction" in evidence_df.columns
        else {}
    )
    sup = int(counts.get("supporting", 0))
    con = int(counts.get("contradicting", 0))
    neu = int(counts.get("neutral", 0))
    unc = int(counts.get("uncertain_requires_review", 0))

    prior_history: list[dict[str, Any]] = []
    if history_path.exists():
        import json

        prior_history = json.loads(history_path.read_text(encoding="utf-8"))

    prev_conclusion = prior_history[-1].get("conclusion") if prior_history else None
    curr_conclusion = thesis.get("conclusion")
    if not prior_history:
        delta_status = "initial_baseline"
    elif curr_conclusion != prev_conclusion:
        delta_status = f"conclusion_changed ({prev_conclusion} -> {curr_conclusion})"
    else:
        delta_status = "unchanged"

    version_entry = {
        "version": len(prior_history) + 1,
        "timestamp_utc": now,
        "ticker": ticker,
        "conclusion": curr_conclusion,
        "evidence_counts": {"supporting": sup, "contradicting": con, "neutral": neu, "uncertain_requires_review": unc},
        "delta_from_prior": delta_status,
    }
    updated_history = prior_history + [version_entry]

    monitor_summary = {
        "ticker": ticker,
        "evaluated_at_utc": now,
        "total_evidence_items": int(len(evidence_df)),
        "supporting_count": sup,
        "contradicting_count": con,
        "neutral_count": neu,
        "uncertain_requires_review_count": unc,
        "thesis_version": version_entry["version"],
        "thesis_delta": delta_status,
        "supported_source_types": ["SEC 10-K/10-Q filings", "Phase 7 forensic panel", "Phase 1-6 financials", "FRED macro series"],
        "continuous_internet_monitoring": False,
    }
    return monitor_summary, updated_history
