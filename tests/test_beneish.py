"""Unit tests for Beneish M-Score engine (normal, edge cases, missing/zero)."""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.beneish import compute_beneish_panel
from erp_core.forensics.common import STATUS_INVALID_DENOMINATOR, STATUS_MISSING_INPUT, STATUS_REQUIRES_REVIEW, STATUS_VALID


def _sample_df():
    return pd.DataFrame([
        dict(fiscal_year=2023, revenue=1000.0, gross_profit=400.0, receivables=100.0,
             current_assets=300.0, ppe_net=400.0, total_assets=1000.0, da=50.0,
             sga=200.0, net_income_continuing=100.0, cfo=120.0, short_term_debt=50.0, long_term_debt=200.0),
        dict(fiscal_year=2024, revenue=1200.0, gross_profit=450.0, receivables=150.0,
             current_assets=350.0, ppe_net=420.0, total_assets=1200.0, da=55.0,
             sga=240.0, net_income_continuing=130.0, cfo=90.0, short_term_debt=60.0, long_term_debt=240.0),
    ])


def test_beneish_hand_calculated_exact():
    res = compute_beneish_panel(_sample_df()).iloc[0]
    dsri = (150 / 1200) / (100 / 1000)       # 1.25
    gmi = (400 / 1000) / (450 / 1200)        # 0.4 / 0.375 = 1.066667
    aqi = (1 - 770 / 1200) / (1 - 700 / 1000)  # 0.358333 / 0.3 = 1.194444
    sgi = 1200 / 1000                        # 1.2
    depi = (50 / 450) / (55 / 475)           # 0.111111 / 0.115789 = 0.959596
    sgai = (240 / 1200) / (200 / 1000)       # 1.0
    tata = (130 - 90) / 1200                 # 0.033333
    lvgi = (300 / 1200) / (250 / 1000)       # 1.0
    m = -4.84 + 0.920 * dsri + 0.528 * gmi + 0.404 * aqi + 0.892 * sgi + 0.115 * depi - 0.172 * sgai + 4.679 * tata - 0.327 * lvgi
    assert abs(res["dsri"] - dsri) < 1e-3
    assert abs(res["m_score"] - m) < 1e-3
    assert res["data_quality_status"] == STATUS_VALID


def test_beneish_missing_and_zero_denominators_never_coerced():
    df = _sample_df()
    df.loc[1, "receivables"] = np.nan
    res = compute_beneish_panel(df).iloc[0]
    assert np.isnan(res["dsri"]) and np.isnan(res["m_score"])
    assert res["data_quality_status"] == STATUS_MISSING_INPUT

    df2 = _sample_df()
    df2.loc[0, "revenue"] = 0.0
    res2 = compute_beneish_panel(df2).iloc[0]
    assert np.isnan(res2["sgi"]) and np.isnan(res2["m_score"])
    assert res2["data_quality_status"] == STATUS_INVALID_DENOMINATOR


def test_beneish_non_consecutive_fy_and_extreme_ratio_flag():
    df = _sample_df()
    df.loc[1, "fiscal_year"] = 2025
    res = compute_beneish_panel(df).iloc[0]
    assert np.isnan(res["m_score"]) and res["screening_flag"] == "not_applicable_non_consecutive_fy"

    df_ext = _sample_df()
    df_ext.loc[1, "receivables"] = 900.0  # DSRI = 7.5 > 5.0
    res_ext = compute_beneish_panel(df_ext).iloc[0]
    assert res_ext["extreme_ratio_flag"] and res_ext["data_quality_status"] == STATUS_REQUIRES_REVIEW
