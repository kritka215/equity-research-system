"""
Phase 6 — Cross-Industry Generalization & Business-Model Validation Tests.

Covers:
  - Microsoft (MSFT) & Hindustan Unilever (HINDUNILVR.NS) onboarding & isolation
  - Reusable Technology analytics (RPO, deferred rev, SBC, R&D cap bridge, segment drivers)
  - Reusable FMCG analytics (controlled synthetic VPM, unavailable VPM, input-cost sensitivity, negative CCC)
  - Architecture modularity (zero company-specific hardcoding in business_models/)
  - Forecasting & DCF integration + cross-industry comparison
"""
from __future__ import annotations

import inspect
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import dcf, forecast as fc
from erp_core.business_models import (
    get_business_model,
    analyze_technology_economics,
    compute_rd_capitalization_adjustment,
    build_tech_forecast_drivers,
    analyze_fmcg_economics,
    compute_vpm_revenue_bridge,
    model_input_cost_sensitivity,
    build_fmcg_forecast_drivers,
)


def test_p6_configs_and_output_isolation():
    msft = yaml.safe_load((ROOT / "config/MSFT.yaml").read_text(encoding="utf-8"))
    hul = yaml.safe_load((ROOT / "config/HINDUNILVR.yaml").read_text(encoding="utf-8"))
    assert msft["ticker"] == "MSFT" and msft["currency"] == "USD" and msft["fy_end_month"] == 6
    assert hul["ticker"] == "HINDUNILVR.NS" and hul["currency"] == "INR" and hul["fy_end_month"] == 3
    assert msft["business_model"] == "technology_software"
    assert hul["business_model"] == "consumer_staples_fmcg"
    assert (ROOT / "data/processed/msft/canonical_annual_history.csv").exists()
    assert (ROOT / "data/processed/hindunilvr/canonical_annual_history.csv").exists()


def test_p6_msft_sec_provenance_and_tech_economics():
    norm = pd.read_csv(ROOT / "data/processed/msft/normalized_msft_financials.csv")
    assert (norm["accounting_standard"] == "US_GAAP").all()
    rev26 = norm[(norm["fiscal_year"] == 2026) & (norm["metric_name"] == "revenue")].iloc[0]
    assert rev26["value_m"] == 331839.0 and rev26["value_status"] == "reported"

    tech = pd.read_csv(ROOT / "data/processed/msft/tech_economics.csv", index_col=0)
    assert tech.loc[2026, "rpo"] == 684000.0
    assert tech.loc[2026, "rpo_to_revenue"] > 2.0
    assert abs(tech.loc[2026, "fcf_ex_sbc"] - (tech.loc[2026, "fcf"] - tech.loc[2026, "sbc"])) < 1e-6

    rd_bridge = pd.read_csv(ROOT / "data/processed/msft/rd_capitalization_reconciliation.csv", index_col=0)
    assert rd_bridge.loc[2026, "adjusted_ebit"] > rd_bridge.loc[2026, "reported_ebit"]
    assert rd_bridge.loc[2026, "unamortized_rd_asset"] > 0


def test_p6_hul_ind_as_and_fmcg_economics():
    norm = pd.read_csv(ROOT / "data/processed/hindunilvr/normalized_hul_financials.csv")
    assert (norm["accounting_standard"] == "IND_AS_116").all()
    assert "INR" in set(norm["original_currency"])

    fmcg = pd.read_csv(ROOT / "data/processed/hindunilvr/fmcg_economics.csv", index_col=0)
    assert fmcg.loc[2026, "ccc"] < -50.0  # Structural negative working capital
    assert 0.10 < fmcg.loc[2026, "ap_pct_revenue"] < 0.16

    lim = pd.read_csv(ROOT / "data/processed/hindunilvr/industry/hul_disclosure_limitations.csv")
    assert "unavailable" in set(lim["status"])


def test_p6_controlled_vpm_and_input_cost_sensitivity():
    # Controlled synthetic VPM test: (1 + 0.05) * (1 + 0.03) * (1 + 0.01) - 1 = 0.092315
    vpm = compute_vpm_revenue_bridge(volume_growth=0.05, price_growth=0.03, mix_growth=0.01)
    assert vpm["status"] == "calculated"
    assert abs(vpm["implied_revenue_growth"] - 0.092315) < 1e-6

    # Undisclosed VPM must return unavailable, never 0
    vpm_missing = compute_vpm_revenue_bridge(volume_growth=None, price_growth=0.03)
    assert vpm_missing["status"] == "unavailable" and np.isnan(vpm_missing["implied_revenue_growth"])

    # Input cost sensitivity: higher COGS shock with 0% pass-through reduces gross margin
    sens = model_input_cost_sensitivity(base_revenue=1000.0, base_cogs=500.0, base_ebit=200.0)
    s_pos = sens[(sens["cogs_shock_bps"] == 200) & (sens["pass_through_rate"] == 0.0)].iloc[0]
    assert s_pos["gm_delta_bps"] < 0


def test_p6_business_model_engines_reusable_and_generic():
    # Verify no company tickers hardcoded inside erp_core/business_models/
    for mod_name in ("common.py", "technology.py", "consumer_staples.py"):
        src = (ROOT / "erp_core/business_models" / mod_name).read_text(encoding="utf-8")
        for forbidden in ("MSFT", "HINDUNILVR", "NKE", "ADS.DE"):
            assert forbidden not in src, f"{forbidden} hardcoded in {mod_name}"

    assert get_business_model("technology_software").name.startswith("Technology")
    assert get_business_model("consumer_staples_fmcg").name.startswith("Consumer")

    # Reusable segment-weighted tech driver builder (for any hypothetical tech company)
    asm_tech = build_tech_forecast_drivers(
        horizon=3,
        segment_growth={"cloud": [0.20, 0.18, 0.15], "software": [0.08, 0.07, 0.06]},
        segment_weights={"cloud": 0.6, "software": 0.4},
        rd_pct=0.12, sm_pct=0.08, ga_pct=0.03,
    )
    assert abs(asm_tech.revenue_growth[0] - (0.6 * 0.20 + 0.4 * 0.08)) < 1e-6
    assert abs(asm_tech.sga_pct[0] - 0.23) < 1e-6

    # Reusable VPM FMCG driver builder
    asm_fmcg = build_fmcg_forecast_drivers(horizon=2, volume_growth=0.04, price_growth=0.02, mix_growth=0.01)
    assert abs(asm_fmcg.revenue_growth[0] - ((1.04 * 1.02 * 1.01) - 1.0)) < 1e-6


def test_p6_forecasts_dcf_and_cross_industry_outputs():
    for slug in ("msft", "hindunilvr"):
        bs = pd.read_csv(ROOT / f"data/processed/{slug}/forecasting/forecast_balance_sheet.csv")
        assert set(bs["scenario"]) == {"Base", "Bear", "Bull"}
        assert bs["check"].abs().max() < 1e-4

        dcf_sum = pd.read_csv(ROOT / f"data/processed/{slug}/valuation/dcf_summary.csv")
        assert len(dcf_sum) >= 4

    hul_dcf = pd.read_csv(ROOT / "data/processed/hindunilvr/valuation/dcf_summary.csv")
    assert "PROVISIONAL" in str(hul_dcf["status"].iloc[0])

    ci = pd.read_csv(ROOT / "data/processed/cross_industry/cross_industry_comparison.csv")
    assert set(["nke", "ads", "msft", "hul"]).issubset(ci.columns)
    assert len(ci) >= 15

    # Peer benchmarking files exist and exclude subject ticker
    msft_peers = pd.read_csv(ROOT / "data/processed/msft/industry/tech_peer_benchmarking.csv")
    hul_peers = pd.read_csv(ROOT / "data/processed/hindunilvr/industry/fmcg_peer_benchmarking.csv")
    assert "MSFT" not in set(msft_peers["ticker"])
    assert "HINDUNILVR.NS" not in set(hul_peers["ticker"])


def test_p6_remediation_hul_continuing_ni_and_discontinued_preserved():
    # F6-05: HUL FY2026 canonical net_income must be continuing operations (106,520M), not 150,400M
    canon = pd.read_csv(ROOT / "data/processed/hindunilvr/canonical_annual_history.csv", index_col=0)
    assert abs(canon.loc[2026, "net_income"] - 106520.0) < 1.0
    disc = pd.read_csv(ROOT / "data/processed/hindunilvr/hul_fmcg_disclosures.csv", index_col=0)
    assert abs(disc.loc[2026, "total_net_income_reported"] - 150400.0) < 1.0
    assert abs(disc.loc[2026, "discontinued_operations_net_income"] - 44070.0) < 1.0
    rat = pd.read_csv(ROOT / "data/processed/hindunilvr/performance_ratios.csv", index_col=0)
    assert 0.20 < rat.loc[2026, "roe"] < 0.24
    assert 1.00 < rat.loc[2026, "cfo_to_net_income"] < 1.10


def test_p6_remediation_hul_annual_report_reconciliation():
    # F6-06: Reconciliation output exists and preserves verified vs unverified statuses
    rec = pd.read_csv(ROOT / "data/processed/hindunilvr/hul_annual_report_reconciliation.csv")
    assert {"verified_match", "discrepancy_documented", "unverified_official_pdf_unavailable"}.issubset(set(rec["verification_status"]))
    fy26_rev = rec[(rec["fiscal_year"] == 2026) & (rec["metric_name"] == "revenue")].iloc[0]
    assert fy26_rev["difference_inr_m"] == 0.0 and fy26_rev["verification_status"] == "verified_match"


def test_p6_remediation_msft_roic_both_denominators():
    # F6-03: Both year-end IC and average IC ROIC labels exist and differ as expected
    rd = pd.read_csv(ROOT / "data/processed/msft/rd_capitalization_reconciliation.csv", index_col=0)
    assert {"reported_roic_year_end_ic", "rd_adjusted_roic_year_end_ic", "reported_roic_avg_ic", "rd_adjusted_roic_avg_ic"}.issubset(rd.columns)
    assert abs(rd.loc[2026, "reported_roic_year_end_ic"] - 0.3083) < 0.002
    assert rd.loc[2026, "reported_roic_avg_ic"] > rd.loc[2026, "reported_roic_year_end_ic"]


def test_p6_remediation_hul_peer_fx_flow_vs_stock():
    # F6-10: Flow metrics use fy_annual_avg FX while BS stocks use period_end FX
    hp = pd.read_csv(ROOT / "data/processed/hindunilvr/industry/fmcg_peer_normalized.csv")
    b26 = hp[(hp["ticker"] == "BRITANNIA.NS") & (hp["fiscal_year"] == 2026)]
    rev_row = b26[b26["metric_name"] == "revenue"].iloc[0]
    inv_row = b26[b26["metric_name"] == "inventory"].iloc[0]
    assert rev_row["fx_basis"] == "fy_annual_avg"
    assert inv_row["fx_basis"] == "period_end"
    assert rev_row["fx_rate_to_usd"] != inv_row["fx_rate_to_usd"]


def test_p6_jpm_banking_normalization_performance_and_residual_income():
    from erp_core.banking import residual_income_valuation, sensitivity_ke_roe

    norm = pd.read_csv(ROOT / "data/processed/jpm/normalized_jpm_financials.csv")
    assert (norm["accounting_standard"] == "US_GAAP_BANK").all()
    cet1 = norm[(norm["fiscal_year"] == 2025) & (norm["metric_name"] == "cet1_ratio")].iloc[0]
    assert cet1["value_status"] == "unavailable_in_companyfacts_json"

    bp = pd.read_csv(ROOT / "data/processed/jpm/banking_performance.csv", index_col=0)
    assert 0.015 < bp.loc[2025, "nim_on_avg_assets"] < 0.035
    assert 0.14 < bp.loc[2025, "roe"] < 0.20
    assert bp.loc[2025, "rotce"] > bp.loc[2025, "roe"]
    assert 0.45 < bp.loc[2025, "cost_to_income_ratio"] < 0.60

    ri_sum = pd.read_csv(ROOT / "data/processed/jpm/valuation/residual_income_summary.csv").iloc[0]
    expected_eq = ri_sum["bv_0_usd_m"] + ri_sum["pv_ri_explicit_usd_m"] + ri_sum["pv_terminal_ri_usd_m"]
    assert abs(ri_sum["equity_value_usd_m"] - expected_eq) < 0.5
    assert abs(ri_sum["value_per_share_usd"] - ri_sum["equity_value_usd_m"] / ri_sum["shares_m"]) < 0.05

    # Sensitivity monotonicity: higher Ke -> lower value; higher terminal ROE -> higher value
    grid = pd.read_csv(ROOT / "data/processed/jpm/valuation/residual_income_sensitivity.csv", index_col=0)
    assert (grid.diff(axis=0).dropna() < 0).all().all()
    assert (grid.diff(axis=1).dropna(axis=1) > 0).all().all()

    # Controlled synthetic Residual Income test: when ROE == Ke, Equity Value == BV_0
    syn = residual_income_valuation(bv_0=1000.0, shares_m=100.0, ke=0.10, forecast_roe=[0.10, 0.10], payout_ratio=0.5, terminal_roe=0.10, terminal_growth=0.03)
    assert abs(syn["equity_value"] - 1000.0) < 1e-6 and abs(syn["implied_p_bv"] - 1.0) < 1e-6
