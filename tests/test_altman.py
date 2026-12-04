"""Unit tests for formulation-aware Altman Z-Score engine."""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.altman import compute_altman_panel
from erp_core.forensics.common import STATUS_NOT_APPLICABLE, STATUS_MISSING_INPUT


def test_altman_all_formulations_and_bank_exclusion():
    df = pd.DataFrame([
        dict(fiscal_year=2025, current_assets=400.0, current_liabilities=200.0, total_assets=1000.0,
             retained_earnings=300.0, operating_income=150.0, market_cap=2000.0, equity=600.0,
             total_liabilities=400.0, revenue=1200.0)
    ])
    z_pub = compute_altman_panel(df, "public_manufacturing").iloc[0]
    # 1.2*0.2 + 1.4*0.3 + 3.3*0.15 + 0.6*5.0 + 1.0*1.2 = 0.24 + 0.42 + 0.495 + 3.0 + 1.2 = 5.355
    assert z_pub["formulation"] == "Z_public_manufacturing"
    assert abs(z_pub["z_score"] - 5.355) < 1e-3 and z_pub["distress_zone"] == "safe"

    z_priv = compute_altman_panel(df, "private_manufacturing").iloc[0]
    assert z_priv["formulation"] == "Z_prime_private_manufacturing"

    z_non = compute_altman_panel(df, "non_manufacturing").iloc[0]
    # 6.56*0.2 + 3.26*0.3 + 6.72*0.15 + 1.05*1.5 = 1.312 + 0.978 + 1.008 + 1.575 = 4.873
    assert z_non["formulation"] == "Z_double_prime_non_manufacturing"
    assert abs(z_non["z_score"] - 4.873) < 1e-3

    z_bank = compute_altman_panel(df, "bank").iloc[0]
    assert np.isnan(z_bank["z_score"]) and z_bank["data_quality_status"] == STATUS_NOT_APPLICABLE

    df_no_mc = df.copy()
    df_no_mc["market_cap"] = np.nan
    z_miss = compute_altman_panel(df_no_mc, "public_manufacturing").iloc[0]
    assert np.isnan(z_miss["z_score"]) and z_miss["data_quality_status"] == STATUS_MISSING_INPUT
