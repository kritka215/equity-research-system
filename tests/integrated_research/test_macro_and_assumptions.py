"""Tests for Phase 10 macro transmission, assumption register, and lineage."""

from erp_core.integrated_research.assumption_register import build_assumption_register
from erp_core.integrated_research.macro_transmission import build_macro_driver_map
from erp_core.integrated_research.orchestration import build_research_context


def test_macro_transmission_and_assumption_lineage():
    ctx = build_research_context("MSFT")
    macro = build_macro_driver_map(ctx)
    codes = {d["macro_code"] for d in macro["drivers"]}
    assert "DGS10" in codes
    assert "INDIRLTLT01STM" not in codes  # India yield should not attach to US tech

    asm_df, lineage, val = build_assumption_register(ctx, macro)
    assert not asm_df.empty
    assert val["status"] == "PASS"
    assert set(asm_df["source_type"]).issubset(
        {"FACT", "MANAGEMENT GUIDANCE", "EXTERNAL ESTIMATE", "MODEL ESTIMATE", "ANALYST JUDGMENT"}
    )
    assert lineage["edge_count"] > 0
