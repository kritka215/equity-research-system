"""
Phase 4 — Stage 2 Unit & Integration Tests.

Tests the normalized research-data layer, peer_benchmarking, industry_metrics,
and forecast_bridge modules without touching frozen Phases 1-3 or tests/test_core.py.
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import pytest

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import peer_benchmarking as pb, industry_metrics as im, forecast_bridge as fb


def _sample_norm_df() -> pd.DataFrame:
    base = {
        "period_start": "2025-01-01", "period_end": "2025-12-31",
        "comparability_flag": "test", "local_currency": "USD",
        "value_local_m": 100.0, "value_usd_m": 100.0, "value_status": "reported",
    }
    rows = [
        # Subject NKE (US GAAP)
        {**base, "ticker": "NKE", "peer_group": "subject", "fiscal_year": 2025, "accounting_basis": "US_GAAP_ASC842", "lease_treatment": "operating_in_ebit", "metric_name": "revenue", "value_usd_m": 1000.0},
        {**base, "ticker": "NKE", "peer_group": "subject", "fiscal_year": 2025, "accounting_basis": "US_GAAP_ASC842", "lease_treatment": "operating_in_ebit", "metric_name": "cost_of_revenue", "value_usd_m": 600.0},
        {**base, "ticker": "NKE", "peer_group": "subject", "fiscal_year": 2025, "accounting_basis": "US_GAAP_ASC842", "lease_treatment": "operating_in_ebit", "metric_name": "gross_profit", "value_usd_m": 400.0},
        {**base, "ticker": "NKE", "peer_group": "subject", "fiscal_year": 2025, "accounting_basis": "US_GAAP_ASC842", "lease_treatment": "operating_in_ebit", "metric_name": "operating_income", "value_usd_m": 100.0},
        {**base, "ticker": "NKE", "peer_group": "subject", "fiscal_year": 2025, "accounting_basis": "US_GAAP_ASC842", "lease_treatment": "operating_in_ebit", "metric_name": "da", "value_usd_m": 20.0},
        # IFRS 16 peer WITH lease_payments (adjusted)
        {**base, "ticker": "ONON", "peer_group": "specialist_premium", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "CHF", "metric_name": "revenue", "value_usd_m": 500.0},
        {**base, "ticker": "ONON", "peer_group": "specialist_premium", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "CHF", "metric_name": "operating_income", "value_usd_m": 60.0},
        {**base, "ticker": "ONON", "peer_group": "specialist_premium", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "CHF", "metric_name": "da", "value_usd_m": 30.0},
        {**base, "ticker": "ONON", "peer_group": "specialist_premium", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "CHF", "metric_name": "lease_payments", "value_usd_m": 15.0},
        # IFRS 16 peer WITHOUT lease_payments (not comparable) + genuine zero inventory vs unavailable receivables
        {**base, "ticker": "ADS.DE", "peer_group": "direct_global", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "EUR", "metric_name": "revenue", "value_usd_m": 800.0},
        {**base, "ticker": "ADS.DE", "peer_group": "direct_global", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "EUR", "metric_name": "operating_income", "value_usd_m": 80.0},
        {**base, "ticker": "ADS.DE", "peer_group": "direct_global", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "EUR", "metric_name": "da", "value_usd_m": 40.0},
        {**base, "ticker": "ADS.DE", "peer_group": "direct_global", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "EUR", "metric_name": "receivables", "value_local_m": 0.0, "value_usd_m": 0.0, "value_status": "unavailable"},
        {**base, "ticker": "ADS.DE", "peer_group": "direct_global", "fiscal_year": 2025, "accounting_basis": "IFRS_16", "lease_treatment": "capitalized_on_bs", "local_currency": "EUR", "metric_name": "long_term_debt", "value_local_m": 0.0, "value_usd_m": 0.0, "value_status": "confirmed_zero"},
    ]
    return pd.DataFrame(rows)


def test_p4_subject_excluded_from_peer_selection_and_medians():
    df = _sample_norm_df()
    peers_only = pb.select_peers(df, subject_ticker="NKE")
    assert "NKE" not in set(peers_only["ticker"])
    spec = pb.select_peers(df, subject_ticker="NKE", peer_groups=["specialist_premium"])
    assert set(spec["ticker"]) == {"ONON"}


def test_p4_unavailable_never_becomes_zero_and_ifrs16_comparability():
    df = _sample_norm_df()
    bench = pb.compute_peer_metrics(df)
    ads = bench[bench["ticker"] == "ADS.DE"].iloc[0]
    onon = bench[bench["ticker"] == "ONON"].iloc[0]
    nke = bench[bench["ticker"] == "NKE"].iloc[0]

    # Unavailable receivables stays NaN (never 0 -> DSO stays NaN), while confirmed_zero debt is 0.0
    assert pd.isna(ads["dso_days"])
    assert ads["long_term_debt"] == 0.0
    assert pd.isna(ads["ebitda_margin_lease_adjusted_proxy"])
    assert "Not_Comparable" in ads["lease_adjustment_status"]

    # ONON reported EBITDA margin = (60+30)/500 = 0.18; lease_adjusted_proxy = (90-15)/500 = 0.15
    assert abs(onon["ebitda_margin_reported"] - 0.18) < 1e-12
    assert abs(onon["ebitda_margin_lease_adjusted_proxy"] - 0.15) < 1e-12
    assert "Proxy" in onon["lease_adjustment_status"]
    # NKE US GAAP native: reported == lease_adjusted_proxy
    assert abs(nke["ebitda_margin_reported"] - nke["ebitda_margin_lease_adjusted_proxy"]) < 1e-12


def test_p4_fx_translation_directions():
    from src.industry.normalize_industry_data import _fx_rates_for_period
    idx = pd.date_range("2025-01-01", "2025-12-31", freq="B")
    dexuseu = pd.Series(1.10, index=idx)  # USD per 1 EUR -> multiply by 1.10
    dexszus = pd.Series(0.80, index=idx)  # CHF per 1 USD -> divide by 0.80 (mult = 1.25)
    eur_avg, eur_end = _fx_rates_for_period("EUR", "2025-01-01", "2025-12-31", dexuseu, dexszus)
    chf_avg, chf_end = _fx_rates_for_period("CHF", "2025-01-01", "2025-12-31", dexuseu, dexszus)
    assert abs(eur_avg - 1.10) < 1e-12 and abs(eur_end - 1.10) < 1e-12
    assert abs(chf_avg - 1.25) < 1e-12 and abs(chf_end - 1.25) < 1e-12


def test_p4_segment_reconciliation_independent_dimensions():
    seg = pd.DataFrame([
        {"dimension": "Product", "fiscal_year": 2024, "revenue_usd_m": 500.0, "data_status": "reported"},
        {"dimension": "Product", "fiscal_year": 2024, "revenue_usd_m": 400.0, "data_status": "reported"},
        {"dimension": "Geography", "fiscal_year": 2024, "revenue_usd_m": 950.0, "data_status": "reported"},
        {"dimension": "Channel", "fiscal_year": 2025, "revenue_usd_m": np.nan, "data_status": "unavailable"},
        {"dimension": "Channel", "fiscal_year": 2025, "revenue_usd_m": 400.0, "data_status": "reported"},
    ])
    rec = im.reconcile_segments_by_dimension(seg, {2024: 1000.0, 2025: 900.0})
    prod = rec[(rec["dimension"] == "Product") & (rec["fiscal_year"] == 2024)].iloc[0]
    geo = rec[(rec["dimension"] == "Geography") & (rec["fiscal_year"] == 2024)].iloc[0]
    ch25 = rec[(rec["dimension"] == "Channel") & (rec["fiscal_year"] == 2025)].iloc[0]
    assert prod["dimension_sum_usd_m"] == 900.0 and prod["reconciliation_diff_usd_m"] == 100.0
    assert prod["reconciliation_status"] == "unreconciled_difference"
    assert geo["dimension_sum_usd_m"] == 950.0 and geo["reconciliation_diff_usd_m"] == 50.0
    assert ch25["reconciliation_status"] == "incomplete_dimension_disclosures" and pd.isna(ch25["dimension_sum_usd_m"])


def test_p4_market_share_denominator_and_hhi_qualification():
    rev = pd.DataFrame([{"ticker": "A", "revenue_usd_m": 600.0}, {"ticker": "B", "revenue_usd_m": 400.0}])
    shares, meta = im.compute_tracked_universe_share(rev, universe_coverage="partial_public_peers")
    assert abs(shares["tracked_universe_share"].sum() - 1.0) < 1e-12
    assert meta["hhi_metric_name"] == "tracked_universe_hhi"
    assert abs(meta["hhi_value"] - (60.0 ** 2 + 40.0 ** 2)) < 1e-6
    with pytest.raises(ValueError, match="Invalid denominator"):
        im.compute_tracked_universe_share(rev, external_tam_usd_m=500.0)


def test_p4_tariff_provenance_and_sensitivity_separation():
    tar = pd.DataFrame([{
        "hs_code": "6404.11", "product_category": "Footwear", "origin_country": "Vietnam",
        "destination_market": "US", "tariff_rate": 0.20, "rate_type": "MFN",
        "effective_date": "2024-01-01", "official_source_url": "https://hts.usitc.gov/",
        "disclosure_status": "verified_schedule",
    }])
    src = pd.DataFrame([{"origin_country": "Vietnam", "product_category": "Footwear", "share_of_units_pct": 0.50}])
    # Without US import share / customs-to-COGS assumptions, must return UNAVAILABLE
    res_unavail = im.model_tariff_margin_sensitivity(tar, src, 1000.0, 600.0, None, None, 0.10)
    assert "UNAVAILABLE" in res_unavail["status"] and pd.isna(res_unavail["gross_margin_impact_bps"])
    # Missing official_source_url must fail validation
    bad_tar = tar.copy(); bad_tar["official_source_url"] = ""
    with pytest.raises(ValueError, match="official_source_url"):
        im.validate_tariff_schedule(bad_tar)


def test_p4_forecast_bridge_provenance_and_non_destructive():
    ev = fb.EvidenceRecord(
        finding_id="F1", source_id="S1", source_url="https://hts.usitc.gov/",
        source_name="USITC", publication_date="2025-01-01", retrieval_date="2026-11-26",
        observation_date="2025-01-01", evidence_type="FACT", evidence_tier="Tier 1",
        confidence="High", methodology="Direct", limitations="Unit share only",
        financial_transmission_channel="COGS", relevant_forecast_driver="gross_margin",
    )
    ev_df = pd.DataFrame([ev.__dict__])
    prop = fb.BridgeProposal(
        bridge_id="B1", finding_id="F1", target_scenario="Base", driver_name="gross_margin",
        fiscal_years="2027", phase2_baseline_value=0.4280, proposed_adjustment=-0.0050,
        proposed_new_value=0.4230, uncertainty_low=-0.010, uncertainty_high=0.0,
        confidence="Medium", rationale="Tariff headwind sensitivity",
    )
    p2_path = ROOT / "data/processed/nke/forecasting/forecast_assumptions.csv"
    before_bytes = p2_path.read_bytes()
    bridge_df = fb.build_bridge_dataframe([prop], ev_df, phase2_assumptions_path=p2_path)
    assert bridge_df["approval_status"].iloc[0] == "PENDING_ANALYST_REVIEW"
    assert p2_path.read_bytes() == before_bytes  # Strictly non-destructive

    # Baseline mismatch must fail loudly
    bad_prop = fb.BridgeProposal(
        bridge_id="B2", finding_id="F1", target_scenario="Base", driver_name="gross_margin",
        fiscal_years="2027", phase2_baseline_value=0.9999, proposed_adjustment=-0.0050,
        proposed_new_value=0.9949, uncertainty_low=-0.010, uncertainty_high=0.0,
        confidence="Medium", rationale="Wrong baseline",
    )
    with pytest.raises(ValueError, match="does not match Phase 2"):
        fb.build_bridge_dataframe([bad_prop], ev_df, phase2_assumptions_path=p2_path)


def test_p4_homogeneous_group_sample_share():
    rev = pd.DataFrame([
        {"peer_group": "direct_global", "ticker": "ADS.DE", "revenue_usd_m": 750.0},
        {"peer_group": "direct_global", "ticker": "PUM.DE", "revenue_usd_m": 250.0},
    ])
    grp_df = im.compute_group_universe_share(rev)
    assert len(grp_df) == 2
    assert abs(grp_df["group_sample_share"].sum() - 1.0) < 1e-12
    assert abs(grp_df["group_sample_hhi"].iloc[0] - (75.0 ** 2 + 25.0 ** 2)) < 1e-6


def test_p4_nke_normalized_inventory_and_ifrs_verification_flags():
    norm_path = ROOT / "data/processed/nke/industry/normalized_peer_financials.csv"
    if not norm_path.exists():
        pytest.skip("normalized_peer_financials.csv not generated yet")
    df = pd.read_csv(norm_path)
    nke_inv = df[(df["ticker"] == "NKE") & (df["fiscal_year"] == 2025) & (df["metric_name"] == "inventory")].iloc[0]
    assert nke_inv["value_status"] == "derived" and nke_inv["value_usd_m"] > 5000.0
    ads_rev = df[(df["ticker"] == "ADS.DE") & (df["fiscal_year"] == 2025) & (df["metric_name"] == "revenue")].iloc[0]
    assert ads_rev["comparability_flag"] == "IFRS_16_Official_Report_Verified"
    ads_inv = df[(df["ticker"] == "ADS.DE") & (df["fiscal_year"] == 2025) & (df["metric_name"] == "inventory")].iloc[0]
    assert "Secondary_yfinance_Unverified" in ads_inv["comparability_flag"]


def test_p4_stage3_outputs_provenance_and_charts():
    """Verify Stage 3 generated outputs, 14-field evidence register, bridge, and 6 charts."""
    ind_dir = ROOT / "data/processed/nke/industry"
    ev_path = ind_dir / "industry_evidence_register.csv"
    br_path = ind_dir / "forecast_bridge.csv"
    if not ev_path.exists() or not br_path.exists():
        pytest.skip("Stage 3 outputs not generated yet")
    ev_df = pd.read_csv(ev_path)
    fb.validate_evidence_table(ev_df)
    br_df = pd.read_csv(br_path)
    assert (br_df["approval_status"] == "PENDING_ANALYST_REVIEW").all()
    assert len(br_df) >= 3
    for png in (
        "01_industry_macro_demand.png",
        "02_peer_growth_vs_ebit.png",
        "03_brand_pricing_gm_dio.png",
        "04_nke_segment_dimensions.png",
        "05_supply_chain_sourcing_tariffs.png",
        "06_tracked_sample_share_trajectory.png",
    ):
        p = ind_dir / png
        assert p.exists() and p.stat().st_size > 1000, f"Missing or empty chart: {png}"
