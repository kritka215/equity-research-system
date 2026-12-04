"""Tests for Phase 9 portfolio construction and weight constraints."""

import pandas as pd
import pytest

from erp_core.backtesting.portfolio import build_target_weights_by_date


def test_long_only_and_long_short_weight_constraints():
    dt = pd.Timestamp("2024-01-31")
    df = pd.DataFrame(
        [
            {"date": dt, "ticker": f"T{i}", "factor_value": float(i), "bucket": 3.0 if i >= 6 else (1.0 if i <= 2 else 2.0)}
            for i in range(9)
        ]
    )
    lo = build_target_weights_by_date(df, mode="long_only", max_weight=0.40)
    w_lo = lo[dt]
    assert sum(w_lo.values()) == pytest.approx(1.0)
    assert max(w_lo.values()) <= 0.40 + 1e-9

    ls = build_target_weights_by_date(df, mode="long_short", max_weight=0.40)
    w_ls = ls[dt]
    assert sum(w_ls.values()) == pytest.approx(0.0)
    assert sum(abs(v) for v in w_ls.values()) == pytest.approx(2.0)
