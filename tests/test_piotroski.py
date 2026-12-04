"""Unit tests for Piotroski 9-signal F-Score engine."""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.piotroski import compute_piotroski_panel
from erp_core.forensics.common import STATUS_PARTIAL, STATUS_VALID


def test_piotroski_perfect_9_and_partial_missing():
    df = pd.DataFrame([
        dict(fiscal_year=2023, revenue=1000.0, gross_profit=400.0, net_income_continuing=80.0,
             cfo=90.0, total_assets=1000.0, long_term_debt=300.0, current_assets=200.0,
             current_liabilities=150.0, shares_basic=100.0),
        dict(fiscal_year=2024, revenue=1300.0, gross_profit=585.0, net_income_continuing=130.0,
             cfo=160.0, total_assets=1100.0, long_term_debt=200.0, current_assets=300.0,
             current_liabilities=150.0, shares_basic=98.0),
    ])
    r = compute_piotroski_panel(df).iloc[0]
    assert r["f_score_total"] == 9.0
    assert r["signals_available"] == 9 and r["data_quality_status"] == STATUS_VALID

    # Missing current_assets -> partial score (8 signals), total score must be NaN
    df2 = df.copy()
    df2.loc[1, "current_assets"] = np.nan
    r2 = compute_piotroski_panel(df2).iloc[0]
    assert np.isnan(r2["f6_cr_higher"])
    assert np.isnan(r2["f_score_total"])
    assert r2["f_score_partial"] == 8 and r2["signals_available"] == 8
    assert r2["data_quality_status"] == STATUS_PARTIAL
