"""Tests for Phase 10 valuation bridge, report JSON/Markdown/PDF consistency."""

from pathlib import Path

from erp_core.integrated_research.assumption_register import build_assumption_register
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


def test_report_generation_json_markdown_pdf_and_labels(tmp_path: Path):
    ctx = build_research_context("HINDUNILVR.NS")
    macro = build_macro_driver_map(ctx)
    asm_df, _, asm_val = build_assumption_register(ctx, macro)
    scens, bridge = build_scenario_and_valuation_bridge(ctx, macro, asm_df)
    ev_df = build_evidence_registry(ctx)
    props, thesis = build_investment_thesis(ctx, ev_df, asm_df, bridge)
    mon, _ = evaluate_evidence_and_update_history(ctx.ticker, ev_df, thesis, tmp_path / "hist.json")

    rjson = assemble_report_json(ctx, macro, asm_df, asm_val, scens, bridge, props, thesis, ev_df, mon)
    md = render_markdown_from_json(rjson)
    val = validate_report_outputs(rjson, md, asm_val, bridge)
    assert val["status"] == "PASS"
    assert "INR" in md
    assert "[FACT]" in md
    assert "[MODEL ESTIMATE]" in md
    assert "[ANALYST JUDGMENT]" in md

    pdf_path = tmp_path / "test_report.pdf"
    assert render_pdf_from_markdown(md, pdf_path)
    assert pdf_path.exists() and pdf_path.stat().st_size > 1000


def test_macro_rate_shock_propagates_to_valuation():
    from erp_core.integrated_research.scenario_valuation import propagate_macro_shock_to_valuation

    ctx = build_research_context("NKE")
    macro = build_macro_driver_map(ctx)
    asm_df, _, _ = build_assumption_register(ctx, macro)
    _, bridge = build_scenario_and_valuation_bridge(ctx, macro, asm_df)

    up = propagate_macro_shock_to_valuation(ctx, bridge, macro_code="DGS10", rate_shock_bps=100.0)
    down = propagate_macro_shock_to_valuation(ctx, bridge, macro_code="DGS10", rate_shock_bps=-100.0)
    assert up["shocked_value"] < bridge["base_implied_value"]
    assert down["shocked_value"] > bridge["base_implied_value"]
