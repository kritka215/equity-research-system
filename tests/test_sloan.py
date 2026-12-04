"""Unit tests for Sloan Accrual Analysis engine."""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.sloan import compute_sloan_panel


def test_sloan_accrual_persistence_and_negative_earnings():
    df = pd.DataFrame([
        dict(fiscal_year=2022, net_income_continuing=100.0, net_income=100.0, cfo=100.0, total_assets=1000.0),
        dict(fiscal_year=2023, net_income_continuing=150.0, net_income=150.0, cfo=50.0, total_assets=1000.0),   # Accrual = +0.10
        dict(fiscal_year=2024, net_income_continuing=180.0, net_income=220.0, cfo=60.0, total_assets=1200.0),   # Accrual = 120/1100 = +0.1091
        dict(fiscal_year=2025, net_income_continuing=-20.0, net_income=-20.0, cfo=30.0, total_assets=1200.0),   # Negative NI -> CC not meaningful
    ])
    res = compute_sloan_panel(df).set_index("fiscal_year")
    assert abs(res.loc[2023, "accrual_ratio"] - 0.10) < 1e-4
    assert res.loc[2023, "high_accrual_streak_years"] == 1
    assert abs(res.loc[2024, "accrual_ratio"] - (120.0 / 1100.0)) < 1e-4
    assert res.loc[2024, "high_accrual_streak_years"] == 2
    assert res.loc[2024, "net_income_continuing"] == 180.0 and res.loc[2024, "net_income_total"] == 220.0
    assert np.isnan(res.loc[2025, "cash_conversion"])
    assert res.loc[2025, "cash_conversion_status"] == "not_meaningful_non_positive_earnings"
