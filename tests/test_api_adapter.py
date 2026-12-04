"""Tests for Phase 11 local Python API adapter (no modification to frozen Phases 1-10)."""

import pytest

from src.api.server import list_companies, load_company_bundle


def test_list_companies_includes_five_validation_cases():
    comps = list_companies()
    tickers = {c["ticker"] for c in comps}
    for req in ("NKE", "MSFT", "HINDUNILVR.NS", "JPM", "ADS.DE"):
        assert req in tickers


def test_load_company_bundle_returns_real_data_across_archetypes():
    for ticker in ("NKE", "MSFT", "HINDUNILVR.NS", "JPM", "ADS.DE"):
        b = load_company_bundle(ticker)
        assert b["phase10"]["research_report"] is not None
        assert b["phase10"]["company_snapshot"] is not None
        assert len(b["phase10"]["assumption_register"]) >= 2

    with pytest.raises(ValueError):
        load_company_bundle("UNKNOWN_TICKER_999")


def test_load_company_bundle_loads_forecasts_and_valuation_details():
    nke = load_company_bundle("NKE")
    assert len(nke["forecasts"].get("forecast_base_income", [])) > 0
    assert len(nke["forecasts"].get("forecast_bull_income", [])) > 0
    assert len(nke["forecasts"].get("forecast_bear_income", [])) > 0
    assert len(nke["valuation_details"].get("dcf_valuation_summary", [])) > 0
    assert len(nke["valuation_details"].get("dcf_scenario_valuation", [])) > 0
    assert len(nke["valuation_details"].get("comps_peer_multiples", [])) > 0
    assert len(nke["valuation_details"].get("dcf_sensitivity_per_share", [])) > 0

    for ticker in ("MSFT", "HINDUNILVR.NS", "ADS.DE"):
        b = load_company_bundle(ticker)
        assert len(b["forecasts"].get("forecast_base_income", [])) > 0, f"{ticker} missing forecast_base_income"
        assert len(b["valuation_details"]) > 0, f"{ticker} missing valuation_details"

    jpm = load_company_bundle("JPM")
    assert len(jpm["valuation_details"].get("residual_income_summary", [])) > 0
    assert len(jpm["valuation_details"].get("residual_income_schedule", [])) > 0


def test_scenario_split_and_assumption_reconciliation():
    ads = load_company_bundle("ADS.DE")
    # Bundled Base/Bull/Bear balance & cashflow forecasts should be split cleanly (not 18/15 rows)
    assert len(ads["forecasts"]["forecast_base_income"]) == 5
    assert len(ads["forecasts"]["forecast_bull_income"]) == 5
    assert len(ads["forecasts"]["forecast_bear_income"]) == 5
    assert len(ads["forecasts"]["forecast_base_balance"]) == 6
    assert len(ads["forecasts"]["forecast_base_cashflow"]) == 5

    # Core model assumptions must reconcile to valuation_incorporated=True
    asm = ads["phase10"]["assumption_register"]
    wacc_rows = [a for a in asm if a.get("model_variable") == "wacc"]
    assert wacc_rows and wacc_rows[0]["valuation_incorporated"] is True
    assert "dcf.discount_rate" in wacc_rows[0]["affected_model_fields"]
