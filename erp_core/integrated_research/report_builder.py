"""Stage 10G — Structured JSON, Markdown, and PDF report builder + consistency validation."""

from __future__ import annotations

import json
from pathlib import Path
import textwrap
from typing import Any

import pandas as pd

from erp_core.integrated_research.common import utc_timestamp
from erp_core.integrated_research.orchestration import ResearchContext


def assemble_report_json(
    ctx: ResearchContext,
    macro_map: dict[str, Any],
    assumption_df: pd.DataFrame,
    assumption_val: dict[str, Any],
    scenarios: dict[str, Any],
    bridge: dict[str, Any],
    propositions: list[dict[str, Any]],
    thesis: dict[str, Any],
    evidence_df: pd.DataFrame,
    monitor_summary: dict[str, Any],
) -> dict[str, Any]:
    """Assemble authoritative structured JSON report covering all 15 standard sections."""
    now = utc_timestamp()
    hist_tail = ctx.history_df.tail(5).to_dict("records") if not ctx.history_df.empty else []
    fcast_tail = ctx.forecast_income_df.head(5).to_dict("records") if not ctx.forecast_income_df.empty else []
    forensic_tail = ctx.forensic_df.tail(3).to_dict("records") if not ctx.forensic_df.empty else []

    return {
        "metadata": {
            "report_version": "10.1",
            "ticker": ctx.ticker,
            "company_name": ctx.company_name,
            "currency": ctx.currency,
            "valuation_date": ctx.valuation_date,
            "generated_at_utc": now,
            "data_quality_gate": ctx.data_quality_gate,
        },
        "sections": {
            "1_cover_and_overview": ctx.snapshot,
            "2_executive_summary": {
                "conclusion": thesis["conclusion"],
                "rationale": thesis["conclusion_rationale"],
                "base_implied_value": bridge.get("base_implied_value"),
                "market_price": bridge.get("market_price"),
                "base_vs_market_upside_pct": bridge.get("base_vs_market_upside_pct"),
                "supporting_count": thesis["supporting_evidence_count"],
                "contradicting_count": thesis["contradicting_evidence_count"],
            },
            "3_business_model_and_industry": {
                "archetype": ctx.archetype,
                "sector": ctx.snapshot.get("sector"),
                "accounting_standard": ctx.accounting_standard,
                "peers": ctx.snapshot.get("peers", []),
            },
            "4_macro_and_industry_outlook": macro_map,
            "5_historical_financial_performance": {
                "epistemic_label": "FACT",
                "periods": hist_tail,
            },
            "6_financial_forecasts": {
                "epistemic_label": "MODEL ESTIMATE",
                "rows": fcast_tail,
            },
            "7_forensic_accounting": {
                "epistemic_label": "MODEL ESTIMATE",
                "note": "Forensic indicators are screening diagnostics, not proof of fraud or distress.",
                "records": forensic_tail,
            },
            "8_management_and_filing_intelligence": {
                "epistemic_label": "MANAGEMENT GUIDANCE / FACT",
                "nlp_summary": ctx.nlp_summary_df.to_dict("records") if not ctx.nlp_summary_df.empty else [],
                "limitations": [
                    "FinBERT unavailable_dependency in current Python 3.14 environment.",
                    "100-observation human validation dataset remains pending_human_annotation.",
                ],
            },
            "9_valuation": {
                "epistemic_label": "MODEL ESTIMATE",
                "scenarios": scenarios,
                "valuation_bridge": bridge,
            },
            "10_integrated_investment_thesis": {
                "thesis": thesis,
                "propositions": propositions,
            },
            "11_assumption_register_summary": {
                "validation": assumption_val,
                "top_assumptions": assumption_df.head(12).to_dict("records") if not assumption_df.empty else [],
            },
            "12_evidence_monitor": monitor_summary,
            "13_risk_assessment": [p for p in propositions if p["proposition_id"] == "TH-RISK"],
            "14_investment_conclusion": {
                "conclusion": thesis["conclusion"],
                "rationale": thesis["conclusion_rationale"],
                "epistemic_label": "ANALYST JUDGMENT",
            },
            "15_sources_and_methodology": {
                "data_quality_gate": ctx.data_quality_gate,
                "epistemic_taxonomy": ["FACT", "MANAGEMENT GUIDANCE", "EXTERNAL ESTIMATE", "MODEL ESTIMATE", "ANALYST JUDGMENT"],
            },
        },
    }


def render_markdown_from_json(report_json: dict[str, Any]) -> str:
    """Render formatted Markdown report strictly from authoritative report_json."""
    meta = report_json["metadata"]
    sec = report_json["sections"]
    cov = sec["1_cover_and_overview"]
    exe = sec["2_executive_summary"]
    ccy = meta["currency"]

    def _fmt(v: Any) -> str:
        if v is None:
            return "N/A"
        if isinstance(v, float):
            return f"{v:,.2f}"
        return str(v)

    lines = [
        f"# Equity Research Report: {meta['company_name']} ({meta['ticker']})",
        "",
        "## 1. Cover & Company Overview",
        f"- **[FACT] Ticker / Exchange:** {cov['ticker']} / {cov['exchange']}",
        f"- **[FACT] Reporting Currency / Accounting:** {cov['reporting_currency']} / {cov['accounting_standard']}",
        f"- **[FACT] Archetype / Sector:** {cov['archetype']} / {cov['sector']}",
        f"- **[FACT] Valuation Date / Report Generated:** {cov['valuation_date']} / {meta['generated_at_utc']}",
        f"- **[FACT] Market Price:** {_fmt(cov['market_price'])} {ccy} (as of {cov['market_price_date']}, source: {cov['market_price_source']})",
        "",
        "### Data Completeness Gate",
        "| Module | Status | Rows | Notes |",
        "|---|---|---:|---|",
    ]
    for mod, info in meta["data_quality_gate"].items():
        lines.append(f"| {mod} | {info['status']} | {info.get('rows', 0)} | {info['note']} |")

    upside_str = f"{exe['base_vs_market_upside_pct']:+.1%}" if exe.get("base_vs_market_upside_pct") is not None else "N/A"
    lines.extend(
        [
            "",
            "## 2. Executive Summary",
            f"- **[ANALYST JUDGMENT] Conclusion:** **{exe['conclusion']}**",
            f"- **Rationale:** {exe['rationale']}",
            f"- **[MODEL ESTIMATE] Base Intrinsic Value / Market Price:** {_fmt(exe['base_implied_value'])} {ccy} vs {_fmt(exe['market_price'])} {ccy} ({upside_str})",
            f"- **Evidence Balance:** {exe['supporting_count']} supporting vs {exe['contradicting_count']} contradicting items",
            "",
            "## 3. Business Model & Industry Overview",
            f"- **[FACT] Valuation Framework:** {cov['valuation_method']}",
            f"- **[FACT] Peer Universe:** {', '.join(str(p) for p in sec['3_business_model_and_industry']['peers']) or 'None configured'}",
            "",
            "## 4. Macroeconomic Transmission & Outlook",
            "| Macro Driver | Latest Value | Label | Operating Driver | Transmission |",
            "|---|---:|---|---|---|",
        ]
    )
    for d in sec["4_macro_and_industry_outlook"].get("drivers", []):
        lines.append(
            f"| {d['macro_variable']} ({d['macro_code']}) | {_fmt(d['latest_value'])} {d['unit']} | {d['observation_epistemic_label']} / {d['exposure_epistemic_label']} | {d['operating_driver']} | {d['transmission_mechanism']} |"
        )

    lines.extend(["", "## 5. Historical Financial Performance [FACT]"])
    hist = sec["5_historical_financial_performance"]["periods"]
    if hist:
        lines.append("| Fiscal Year | Revenue | Operating Income | Net Income |")
        lines.append("|---|---:|---:|---:|")
        for h in hist:
            rev = h.get("revenue") or h.get("total_revenue")
            oi = h.get("operating_income")
            ni = h.get("net_income_continuing") or h.get("net_income")
            lines.append(f"| {h.get('fiscal_year')} | {_fmt(rev)} | {_fmt(oi)} | {_fmt(ni)} |")
    else:
        lines.append("_Historical financial table unavailable._")

    lines.extend(["", "## 6. Financial Forecasts [MODEL ESTIMATE]"])
    fcast = sec["6_financial_forecasts"]["rows"]
    lines.append(f"- Forecast income rows available: {len(fcast)}" if fcast else "- _No standalone forecast table available for this ticker._")

    lines.extend(["", "## 7. Forensic Accounting & Financial Credibility [MODEL ESTIMATE]"])
    for_recs = sec["7_forensic_accounting"]["records"]
    if for_recs:
        latest_f = for_recs[-1]
        lines.append(
            f"- FY{latest_f.get('fiscal_year')}: Beneish M-Score = {_fmt(latest_f.get('m_score'))} ({latest_f.get('beneish_flag')}), "
            f"Sloan Accrual = {_fmt(latest_f.get('accrual_ratio'))}, Piotroski F-Score = {latest_f.get('f_score_total')}/9, "
            f"Altman Zone = {latest_f.get('distress_zone')}."
        )
    else:
        lines.append(f"- _{meta['data_quality_gate']['forensic_accounting']['note']}_")

    lines.extend(["", "## 8. Management & Filing Intelligence [MANAGEMENT GUIDANCE / FACT]"])
    nlp_s = sec["8_management_and_filing_intelligence"]["nlp_summary"]
    if nlp_s:
        ns = nlp_s[0]
        lines.append(
            f"- Filings parsed: {ns.get('filings_parsed')}/{ns.get('filings_total')}; Guidance items: {ns.get('guidance_items_total')}; "
            f"YoY New Risks: {ns.get('yoy_new_risks')}; Claims: {ns.get('claims_total')}."
        )
    else:
        lines.append("- _Not covered in Phase 8 12-company SEC text corpus._")
    for lim in sec["8_management_and_filing_intelligence"]["limitations"]:
        lines.append(f"- Limitation: {lim}")

    scens = sec["9_valuation"]["scenarios"]["scenarios"]
    lines.extend(
        [
            "",
            "## 9. Valuation & Scenario Bridge [MODEL ESTIMATE]",
            f"- **Bear / Base / Bull ({ccy}/sh):** {_fmt(scens['bear']['implied_value_per_share'])} / {_fmt(scens['base']['implied_value_per_share'])} / {_fmt(scens['bull']['implied_value_per_share'])}",
            f"- **Reconciliation:** {sec['9_valuation']['valuation_bridge']['reconciliation_note']}",
            "",
            "## 10. Integrated Investment Thesis Propositions",
        ]
    )
    for p in sec["10_integrated_investment_thesis"]["propositions"]:
        lines.append(f"### {p['proposition_id']}: {p['category']} ({p['confidence_level']} — {p['status']})")
        lines.append(f"- **Claim:** {p['claim']}")
        if p["supporting_evidence"]:
            lines.append(f"- **Supporting:** {'; '.join(p['supporting_evidence'][:3])}")
        if p["contradicting_evidence"]:
            lines.append(f"- **Contradicting:** {'; '.join(p['contradicting_evidence'][:3])}")

    asm_val = sec["11_assumption_register_summary"]["validation"]
    mon = sec["12_evidence_monitor"]
    lines.extend(
        [
            "",
            "## 11. Assumption Register Summary",
            f"- Total assumptions: {asm_val.get('total_assumptions', 0)} | By class: {asm_val.get('by_source_type', {})} | Validation: {asm_val.get('status')}",
            "",
            "## 12. Evidence Monitor",
            f"- Thesis Version: v{mon['thesis_version']} ({mon['thesis_delta']}) | Items: {mon['total_evidence_items']} (Supporting: {mon['supporting_count']}, Contradicting: {mon['contradicting_count']}, Neutral: {mon['neutral_count']}, Requires Review: {mon['uncertain_requires_review_count']})",
            "",
            "## 13. Risk Assessment",
            "- Macro, competitive, disclosure, and model-uncertainty risks are tracked in `TH-RISK` and `evidence_registry.csv`.",
            "",
            "## 14. Investment Conclusion [ANALYST JUDGMENT]",
            f"- **{sec['14_investment_conclusion']['conclusion']}:** {sec['14_investment_conclusion']['rationale']}",
            "",
            "## 15. Sources, Epistemic Taxonomy & Limitations",
            "- Epistemic labels strictly distinguish `FACT`, `MANAGEMENT GUIDANCE`, `EXTERNAL ESTIMATE`, `MODEL ESTIMATE`, and `ANALYST JUDGMENT`.",
        ]
    )
    return "\n".join(lines)


def render_pdf_from_markdown(md_text: str, pdf_path: Path) -> bool:
    """Render multi-page PDF report cleanly from Markdown text using matplotlib PdfPages."""
    try:
        from matplotlib.backends.backend_pdf import PdfPages
        import matplotlib.pyplot as plt
    except Exception:
        return False

    wrapped_lines: list[str] = []
    for raw in md_text.splitlines():
        if not raw.strip():
            wrapped_lines.append("")
        else:
            wrapped_lines.extend(
                textwrap.wrap(raw, width=96, break_long_words=False, subsequent_indent="  ") or [""]
            )

    lines_per_page = 52
    with PdfPages(pdf_path) as pdf:
        for i in range(0, max(len(wrapped_lines), 1), lines_per_page):
            chunk = "\n".join(wrapped_lines[i : i + lines_per_page])
            fig = plt.figure(figsize=(8.5, 11.0))
            fig.text(0.06, 0.95, chunk, va="top", ha="left", family="monospace", fontsize=8.5)
            pdf.savefig(fig)
            plt.close(fig)
    return True


def validate_report_outputs(
    report_json: dict[str, Any],
    md_text: str,
    assumption_val: dict[str, Any],
    bridge: dict[str, Any],
) -> dict[str, Any]:
    """Validate internal consistency across JSON, Markdown, assumption register, and valuation."""
    checks = {
        "ticker_present_in_markdown": report_json["metadata"]["ticker"] in md_text,
        "currency_present_in_markdown": report_json["metadata"]["currency"] in md_text,
        "epistemic_labels_present": all(lbl in md_text for lbl in ("FACT", "MODEL ESTIMATE", "ANALYST JUDGMENT")),
        "assumption_validation_status": assumption_val.get("status", "UNKNOWN"),
        "valuation_bridge_matches_json": (
            report_json["sections"]["2_executive_summary"]["base_implied_value"]
            == bridge.get("base_implied_value")
        ),
    }
    all_ok = checks["ticker_present_in_markdown"] and checks["currency_present_in_markdown"] and checks["epistemic_labels_present"] and checks["valuation_bridge_matches_json"]
    return {"status": "PASS" if all_ok else "WARN", "checks": checks}
