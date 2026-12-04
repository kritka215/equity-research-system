"""Tests for Phase 10 orchestration, data-quality gate, and industry-aware routing."""

import pytest

from erp_core.integrated_research.orchestration import build_research_context


def test_orchestration_routes_industry_models_and_rejects_unknown_ticker():
    nke = build_research_context("NKE")
    assert nke.ticker == "NKE"
    assert nke.currency == "USD"
    assert nke.valuation_method == "dcf_fcff_and_comps"
    assert nke.data_quality_gate["historical_financials"]["status"] == "available_validated"

    jpm = build_research_context("JPM")
    assert jpm.archetype == "banking"
    assert jpm.valuation_method == "residual_income_banking"
    assert jpm.data_quality_gate["forensic_accounting"]["status"] == "not_applicable"

    with pytest.raises(ValueError):
        build_research_context("INVALID_TICKER_XYZ")
