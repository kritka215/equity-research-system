"""End-to-end Phase 10 integrated equity research orchestrator."""

from __future__ import annotations

import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Any

from erp_core.integrated_research.assumption_register import build_assumption_register
from erp_core.integrated_research.common import ensure_dir, load_integrated_config
from erp_core.integrated_research.evidence_monitor import (
    build_evidence_registry,
    evaluate_evidence_and_update_history,
)
from erp_core.integrated_research.macro_transmission import build_macro_driver_map
from erp_core.integrated_research.orchestration import build_research_context
from erp_core.integrated_research.report_builder import (
    assemble_report_json,
    render_markdown_from_json,
    render_pdf_from_markdown,
    validate_report_outputs,
)
from erp_core.integrated_research.scenario_valuation import build_scenario_and_valuation_bridge
from erp_core.integrated_research.thesis_engine import build_investment_thesis


def build_integrated_research(
    ticker: str,
    config_path: str | Path = "config/integrated_research.yaml",
) -> dict[str, Any]:
    """Run full Phase 10 integrated research pipeline for a single ticker."""
    cfg = load_integrated_config(config_path)
    out_cfg = cfg.get("outputs", {})
    base_dir = ensure_dir(out_cfg.get("base_dir", "data/processed/integrated_research"))

    ctx = build_research_context(ticker, config_path)
    comp_dir = ensure_dir(base_dir / ctx.slug.upper())
    run_id = datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%SZ")
    hist_dir = ensure_dir(comp_dir / "history" / run_id)

    macro_map = build_macro_driver_map(ctx, config_path)
    assumption_df, lineage, assumption_val = build_assumption_register(ctx, macro_map)
    scenarios, bridge = build_scenario_and_valuation_bridge(ctx, macro_map, assumption_df)
    evidence_df = build_evidence_registry(ctx)
    propositions, thesis = build_investment_thesis(ctx, evidence_df, assumption_df, bridge)

    history_path = comp_dir / "thesis_history.json"
    monitor_summary, updated_history = evaluate_evidence_and_update_history(
        ctx.ticker, evidence_df, thesis, history_path
    )

    report_json = assemble_report_json(
        ctx,
        macro_map,
        assumption_df,
        assumption_val,
        scenarios,
        bridge,
        propositions,
        thesis,
        evidence_df,
        monitor_summary,
    )
    md_text = render_markdown_from_json(report_json)
    val_report = validate_report_outputs(report_json, md_text, assumption_val, bridge)

    def _write_bundle(target: Path) -> None:
        (target / "company_snapshot.json").write_text(json.dumps(ctx.snapshot, indent=2, default=str), encoding="utf-8")
        (target / "macro_driver_map.json").write_text(json.dumps(macro_map, indent=2, default=str), encoding="utf-8")
        assumption_df.to_csv(target / "assumption_register.csv", index=False)
        (target / "assumption_lineage.json").write_text(json.dumps(lineage, indent=2, default=str), encoding="utf-8")
        (target / "scenario_analysis.json").write_text(json.dumps(scenarios, indent=2, default=str), encoding="utf-8")
        (target / "valuation_bridge.json").write_text(json.dumps(bridge, indent=2, default=str), encoding="utf-8")
        (target / "thesis_propositions.json").write_text(json.dumps(propositions, indent=2, default=str), encoding="utf-8")
        (target / "investment_thesis.json").write_text(json.dumps(thesis, indent=2, default=str), encoding="utf-8")
        evidence_df.to_csv(target / "evidence_registry.csv", index=False)
        (target / "evidence_monitor.json").write_text(json.dumps(monitor_summary, indent=2, default=str), encoding="utf-8")
        (target / "thesis_history.json").write_text(json.dumps(updated_history, indent=2, default=str), encoding="utf-8")
        (target / "research_report.json").write_text(json.dumps(report_json, indent=2, default=str), encoding="utf-8")
        (target / "research_report.md").write_text(md_text, encoding="utf-8")
        if out_cfg.get("generate_pdf", True):
            render_pdf_from_markdown(md_text, target / "research_report.pdf")
        (target / "validation_report.json").write_text(json.dumps(val_report, indent=2, default=str), encoding="utf-8")

    # Write immutable historical run + latest view
    _write_bundle(hist_dir)
    _write_bundle(comp_dir)

    manifest = {
        "ticker": ctx.ticker,
        "slug": ctx.slug.upper(),
        "run_id": run_id,
        "history_dir": str(hist_dir).replace("\\", "/"),
        "latest_dir": str(comp_dir).replace("\\", "/"),
        "conclusion": thesis["conclusion"],
        "validation_status": val_report["status"],
    }
    (comp_dir / "execution_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (hist_dir / "execution_manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"[build_integrated_research] {ctx.ticker}: conclusion='{thesis['conclusion']}' | val={val_report['status']} -> {comp_dir}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 10 integrated investment thesis and research report.")
    parser.add_argument("--ticker", required=True, help="Target ticker (e.g., NKE, MSFT, HINDUNILVR.NS, JPM, ADS.DE)")
    parser.add_argument("--config", default="config/integrated_research.yaml")
    args = parser.parse_args()
    build_integrated_research(args.ticker, args.config)


if __name__ == "__main__":
    main()
