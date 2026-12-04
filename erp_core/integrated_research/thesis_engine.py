"""Stage 10D — Structured thesis proposition registry and evidence-backed investment thesis."""

from __future__ import annotations

from typing import Any

import pandas as pd

from erp_core.integrated_research.common import utc_timestamp
from erp_core.integrated_research.orchestration import ResearchContext


def build_investment_thesis(
    ctx: ResearchContext,
    evidence_df: pd.DataFrame,
    assumption_df: pd.DataFrame,
    valuation_bridge: dict[str, Any],
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Build structured thesis propositions and overall reasoned conclusion."""
    now = utc_timestamp()

    def _ev_for(prop_id: str, direction: str) -> list[str]:
        if evidence_df.empty:
            return []
        sub = evidence_df[
            (evidence_df["related_thesis_proposition"] == prop_id)
            & (evidence_df["evidence_direction"] == direction)
        ]
        return [f"[{r['source_type']}] {r['normalised_claim']}" for _, r in sub.head(5).iterrows()]

    def _conf_and_status(sup: list[str], con: list[str], has_data: bool) -> tuple[str, str]:
        if not has_data:
            return "Insufficient Evidence", "inconclusive_missing_data"
        if sup and not con:
            return "Medium-High", "supported_by_available_evidence"
        if sup and con:
            return "Medium", "plausible_with_contradicting_evidence"
        if con and not sup:
            return "Medium", "challenged_by_available_evidence"
        return "Low", "neutral_or_inconclusive"

    asm_ids = assumption_df["assumption_id"].tolist() if not assumption_df.empty else []

    pillars = [
        ("TH-QUALITY", "Business Quality", f"{ctx.company_name} ({ctx.ticker}) operates a {ctx.archetype} model under {ctx.accounting_standard}.", not ctx.history_df.empty),
        ("TH-GROWTH", "Growth", f"Revenue trajectory reflects {ctx.snapshot.get('sector')} demand and reinvestment.", not ctx.history_df.empty),
        ("TH-PROFITABILITY", "Profitability", "Operating margins depend on pricing power, mix, and cost discipline.", not ctx.history_df.empty),
        ("TH-HEALTH", "Financial Health", "Balance sheet, cash conversion, and forensic quality indicators remain intact." if ctx.archetype != "banking" else "Capital adequacy, NIM, and ROE anchor banking financial health.", (not ctx.forensic_df.empty) or (ctx.archetype == "banking" and not ctx.history_df.empty)),
        ("TH-VALUATION", "Valuation", f"Intrinsic value assessed via {ctx.valuation_method} relative to market price.", not ctx.valuation_summary_df.empty),
        ("TH-RISK", "Risk", "Macro, competitive, execution, and disclosure risks could impair intrinsic value.", True),
    ]

    propositions: list[dict[str, Any]] = []
    for pid, cat, claim, has_data in pillars:
        sup = _ev_for(pid, "supporting")
        con = _ev_for(pid, "contradicting")
        neu = _ev_for(pid, "neutral")

        # Inject valuation evidence directly into TH-VALUATION
        if pid == "TH-VALUATION":
            mos = valuation_bridge.get("base_vs_market_upside_pct")
            if mos is not None:
                if mos > 0.15:
                    sup.append(f"[MODEL ESTIMATE] Base intrinsic value implies {mos:+.1%} upside vs market price.")
                elif mos < -0.15:
                    con.append(f"[MODEL ESTIMATE] Base intrinsic value implies {mos:+.1%} downside vs market price.")
                else:
                    neu.append(f"[MODEL ESTIMATE] Base intrinsic value is within {mos:+.1%} of market price.")

        conf, status = _conf_and_status(sup, con, has_data)
        propositions.append(
            {
                "proposition_id": pid,
                "category": cat,
                "claim": claim,
                "supporting_evidence": sup,
                "contradicting_evidence": con,
                "neutral_evidence": neu,
                "related_assumptions": asm_ids[:5],
                "valuation_impact": valuation_bridge.get("valuation_method"),
                "confidence_level": conf,
                "status": status,
                "last_updated": now,
            }
        )

    # Reasoned investment conclusion (never forced into Buy/Hold/Sell)
    mos = valuation_bridge.get("base_vs_market_upside_pct")
    dq_val = ctx.data_quality_gate.get("valuation_outputs", {}).get("status", "missing")
    total_sup = sum(len(p["supporting_evidence"]) for p in propositions)
    total_con = sum(len(p["contradicting_evidence"]) for p in propositions)

    if dq_val == "missing" or mos is None or evidence_df.empty:
        conclusion = "Insufficient evidence"
        rationale = "Upstream valuation outputs, market price, or supporting evidence registry items are missing."
    elif dq_val == "available_with_caveats":
        conclusion = "Potentially attractive but requiring further evidence" if mos > 0.15 else "Insufficient evidence"
        rationale = (
            f"Base {ctx.valuation_method} implies {mos:+.1%} vs market price, but valuation is provisional "
            f"({ctx.data_quality_gate['valuation_outputs']['note']})."
        )
    elif mos > 0.15 and total_sup >= total_con:
        conclusion = "Attractive"
        rationale = f"Base intrinsic value implies {mos:+.1%} upside vs market price with {total_sup} supporting vs {total_con} contradicting evidence items."
    elif mos > 0.15:
        conclusion = "Potentially attractive but requiring further evidence"
        rationale = f"Base valuation implies {mos:+.1%} upside, but {total_con} contradicting evidence items require resolution."
    elif mos < -0.15:
        conclusion = "Unattractive"
        rationale = f"Market price exceeds base intrinsic value estimate ({mos:+.1%} implied downside) without compensating margin of safety."
    else:
        conclusion = "Fairly valued"
        rationale = f"Base intrinsic value is within ±15% of market price ({mos:+.1%})."

    thesis = {
        "ticker": ctx.ticker,
        "company_name": ctx.company_name,
        "valuation_method": ctx.valuation_method,
        "conclusion": conclusion,
        "conclusion_rationale": rationale,
        "supporting_evidence_count": total_sup,
        "contradicting_evidence_count": total_con,
        "generated_at_utc": now,
        "confidence_methodology": "Qualitative evidence-quality rubric (not a calibrated probability of investment success).",
    }
    return propositions, thesis
