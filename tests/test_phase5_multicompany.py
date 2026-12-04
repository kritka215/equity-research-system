"""
Phase 5 — Multi-Company Portability & Validation Tests (NKE + ADS.DE).

Validates configuration isolation, Adidas IFRS/EUR normalization,
ratio/working-capital/forecast/WACC/DCF execution, market & industry
intelligence isolation, and cross-company comparison without modifying
any Phase 1-4 tests or frozen modules.
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import performance as perf, forecast as fc, dcf


def test_p5_configs_isolated_and_valid():
    nke = yaml.safe_load((ROOT / "config/NKE.yaml").read_text(encoding="utf-8"))
    ads = yaml.safe_load((ROOT / "config/ADS.yaml").read_text(encoding="utf-8"))
    assert nke["ticker"] == "NKE" and nke["currency"] == "USD" and nke["accounting"] == "us_gaap"
    assert ads["ticker"] == "ADS.DE" and ads["currency"] == "EUR" and ads["accounting"] == "ifrs_16"
    assert nke["include_leases_in_debt"] is False
    assert ads["include_leases_in_debt"] is True
    assert nke["benchmark"] == "^GSPC" and ads["benchmark"] == "^GDAXI"


def test_p5_ads_ifrs_eur_normalization_and_provenance():
    norm_path = ROOT / "data/processed/ads/normalized_ads_financials.csv"
    canon_path = ROOT / "data/processed/ads/canonical_annual_history.csv"
    assert norm_path.exists() and canon_path.exists()
    norm = pd.read_csv(norm_path)
    assert (norm["accounting_standard"] == "IFRS_16").all()
    assert "EUR" in set(norm["original_currency"])
    # Verify EUR->USD direction: DEXUSEU > 1.0 so value_usd_m > value_local_m for FY25 revenue
    r25 = norm[(norm["fiscal_year"] == 2025) & (norm["normalized_concept"] == "revenue")].iloc[0]
    assert r25["value_local_m"] == 24811.0
    assert r25["value_usd_m"] > r25["value_local_m"]
    assert r25["value_status"] == "reported"
    # Derived EPS check
    eps25 = norm[(norm["fiscal_year"] == 2025) & (norm["normalized_concept"] == "eps_diluted")].iloc[0]
    assert eps25["value_status"] == "derived" and eps25["value_local_m"] > 5.0


def test_p5_ads_performance_and_forecast_balance():
    canon = pd.read_csv(ROOT / "data/processed/ads/canonical_annual_history.csv", index_col=0)
    res_p = perf.run_performance(canon, include_leases_in_debt=True)
    assert res_p["ratios"].loc[2025, "gross_margin"] > 0.50
    assert res_p["working_capital"].loc[2025, "ccc"] > 0

    bs = pd.read_csv(ROOT / "data/processed/ads/forecasting/forecast_balance_sheet.csv")
    assert set(bs["scenario"]) == {"Base", "Bear", "Bull"}
    assert bs["check"].abs().max() < 1e-6


def test_p5_ads_eur_valuation_and_currency_consistency():
    dcf_sum = pd.read_csv(ROOT / "data/processed/ads/valuation/dcf_summary.csv")
    base = dcf_sum[dcf_sum["methodology"].str.contains("Gordon")].iloc[0]
    bear = dcf_sum[dcf_sum["methodology"].str.contains("Bear")].iloc[0]
    bull = dcf_sum[dcf_sum["methodology"].str.contains("Bull")].iloc[0]
    assert bear["value_per_share_eur"] < base["value_per_share_eur"] < bull["value_per_share_eur"]
    assert 0.06 < base["wacc"] < 0.11


def test_p5_ads_market_and_industry_isolation():
    mi_risk = pd.read_csv(ROOT / "data/processed/ads/market_intelligence/risk_metrics.csv")
    assert "ADS.DE" in set(mi_risk["ticker"]) and "^GDAXI" in set(mi_risk["ticker"])
    ind_br = pd.read_csv(ROOT / "data/processed/ads/industry/forecast_bridge.csv")
    assert (ind_br["approval_status"] == "PENDING_ANALYST_REVIEW").all()
    assert ind_br["bridge_id"].iloc[0] == "ADS-BR-01"


def test_p5_cross_company_comparison_generated():
    comp = pd.read_csv(ROOT / "data/processed/cross_company/nke_vs_ads_comparison.csv")
    assert len(comp) >= 18
    assert "Accounting Standard" in set(comp["metric"])
    assert "Fiscal Year-End (FY2025)" in set(comp["metric"])


def _reconstruct_ads_method_a_fcff() -> tuple[pd.DataFrame, dict]:
    cfg = yaml.safe_load((ROOT / "config/ADS.yaml").read_text(encoding="utf-8"))
    fcff_df = pd.read_csv(ROOT / "data/processed/ads/forecasting/fcff_schedule.csv")
    base = fcff_df[fcff_df["scenario"] == "Base"].copy().set_index("year")
    base["lease_maint_proxy"] = base["da"] - base["capex"]
    base["total_capex_incl_lease"] = base["da"]
    base["fcff_reconciled"] = (
        base["nopat"] + base["da"] - base["total_capex_incl_lease"] - base["d_nwc"]
    )
    base["reinv_rate_reconciled"] = (
        base["total_capex_incl_lease"] - base["da"] + base["d_nwc"]
    ) / base["nopat"]
    return base, cfg


def test_p5_ifrs16_lease_depreciation_and_reinvestment_consistency():
    base, _ = _reconstruct_ads_method_a_fcff()
    # Original unadjusted schedule has D&A > CapEx (ROU D&A without lease additions)
    assert (base["da"] > base["capex"]).all()
    assert (base["reinvestment_rate"] < 0).all()
    # Method A maintenance-neutral reconstruction restores positive reinvestment in 2027-2030
    assert (base.loc[2027:2030, "reinv_rate_reconciled"] > 0).all()


def test_p5_ifrs16_fcff_reconstruction_exact():
    base, _ = _reconstruct_ads_method_a_fcff()
    recomputed = base["nopat"] + base["da"] - base["total_capex_incl_lease"] - base["d_nwc"]
    assert np.allclose(recomputed.values, base["fcff_reconciled"].values, atol=1e-9)
    assert np.allclose(base["fcff_reconciled"].values, [1962.27, 1882.08, 2207.31, 2510.21, 2768.98], atol=0.05)


def test_p5_ifrs16_lease_inclusive_debt_reconciliation():
    bs = pd.read_csv(ROOT / "data/external/industry/ADS_DE_balance_sheet_raw.csv", index_col=0)
    col = "2025-12-31"
    cur_fin = float(bs.loc["Current Debt", col]) / 1e6
    lt_fin = float(bs.loc["Long Term Debt", col]) / 1e6
    cur_lease = float(bs.loc["Current Capital Lease Obligation", col]) / 1e6
    lt_lease = float(bs.loc["Long Term Capital Lease Obligation", col]) / 1e6
    tot_debt = float(bs.loc["Total Debt", col]) / 1e6
    cash_sti = float(bs.loc["Cash Cash Equivalents And Short Term Investments", col]) / 1e6

    assert cur_fin + lt_fin == 2643.0
    assert cur_lease + lt_lease == 2913.0
    assert cur_fin + lt_fin + cur_lease + lt_lease == tot_debt == 5556.0
    assert tot_debt - cash_sti == 4036.0


def test_p5_ifrs16_enterprise_to_equity_bridge():
    base, cfg = _reconstruct_ads_method_a_fcff()
    common = dict(
        valuation_date=cfg["valuation_date"],
        fy_end_month=int(cfg["fy_end_month"]),
        label_offset=int(cfg["fy_label_offset"]),
        net_debt=4036.0,
        shares_m=float(cfg["market"]["shares_override_m"]),
        mid_year=True,
    )
    res = dcf.value_dcf(base["fcff_reconciled"], 0.080385, 0.025, terminal_method="gordon", **common)
    assert abs(res["equity_value"] - (res["enterprise_value"] - 4036.0)) < 1e-6
    assert abs(res["value_per_share"] - res["equity_value"] / common["shares_m"]) < 1e-6
    assert abs(res["value_per_share"] - 231.62) < 0.05


def test_p5_ifrs16_terminal_value_and_value_driver():
    base, cfg = _reconstruct_ads_method_a_fcff()
    common = dict(
        valuation_date=cfg["valuation_date"],
        fy_end_month=int(cfg["fy_end_month"]),
        label_offset=int(cfg["fy_label_offset"]),
        net_debt=4036.0,
        shares_m=float(cfg["market"]["shares_override_m"]),
        mid_year=True,
        terminal_nopat=float(base["nopat"].iloc[-1]),
    )
    gordon = dcf.value_dcf(base["fcff_reconciled"], 0.080385, 0.025, terminal_method="gordon", **common)
    vd = dcf.value_dcf(base["fcff_reconciled"], 0.080385, 0.025, terminal_method="value_driver", ronic=0.14, **common)
    assert 0.80 < gordon["terminal_value_share"] < 0.85
    assert vd["value_per_share"] < gordon["value_per_share"]
    assert abs(vd["value_per_share"] - 211.10) < 0.05


def test_p5_ifrs16_sensitivity_monotonicity():
    base, cfg = _reconstruct_ads_method_a_fcff()
    grid = dcf.sensitivity_wacc_growth(
        base["fcff_reconciled"],
        0.080385,
        0.025,
        valuation_date=cfg["valuation_date"],
        fy_end_month=int(cfg["fy_end_month"]),
        label_offset=int(cfg["fy_label_offset"]),
        net_debt=4036.0,
        shares_m=float(cfg["market"]["shares_override_m"]),
        mid_year=True,
    )
    # Higher WACC -> lower per-share value; higher g -> higher per-share value
    assert (grid.diff(axis=0).dropna() < 0).all().all()
    assert (grid.diff(axis=1).dropna(axis=1) > 0).all().all()
