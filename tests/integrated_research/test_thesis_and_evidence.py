"""Tests for Phase 10 thesis propositions, evidence monitor, and versioned history."""

import json
from pathlib import Path

from erp_core.integrated_research.assumption_register import build_assumption_register
from erp_core.integrated_research.evidence_monitor import (
    build_evidence_registry,
    evaluate_evidence_and_update_history,
)
from erp_core.integrated_research.macro_transmission import build_macro_driver_map
from erp_core.integrated_research.orchestration import build_research_context
from erp_core.integrated_research.scenario_valuation import build_scenario_and_valuation_bridge
from erp_core.integrated_research.thesis_engine import build_investment_thesis


def test_thesis_and_versioned_evidence_monitor(tmp_path: Path):
    ctx = build_research_context("NKE")
    macro = build_macro_driver_map(ctx)
    asm_df, _, _ = build_assumption_register(ctx, macro)
    _, bridge = build_scenario_and_valuation_bridge(ctx, macro, asm_df)
    ev_df = build_evidence_registry(ctx)
    props, thesis = build_investment_thesis(ctx, ev_df, asm_df, bridge)

    assert len(props) == 6
    assert thesis["conclusion"] in {
        "Attractive",
        "Potentially attractive but requiring further evidence",
        "Fairly valued",
        "Unattractive",
        "Insufficient evidence",
    }

    hist_path = tmp_path / "thesis_history.json"
    mon1, h1 = evaluate_evidence_and_update_history("NKE", ev_df, thesis, hist_path)
    hist_path.write_text(json.dumps(h1), encoding="utf-8")
    mon2, h2 = evaluate_evidence_and_update_history("NKE", ev_df, thesis, hist_path)
    assert mon1["thesis_version"] == 1
    assert mon2["thesis_version"] == 2
    assert mon2["thesis_delta"] == "unchanged"
    assert ev_df["evidence_id"].is_unique

    # Zero-evidence guard: empty evidence must produce Insufficient evidence
    import pandas as pd
    _, empty_thesis = build_investment_thesis(ctx, pd.DataFrame(), asm_df, bridge)
    assert empty_thesis["conclusion"] == "Insufficient evidence"
