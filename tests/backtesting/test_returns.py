"""Tests for Phase 9 return and risk-free calculations."""

import numpy as np
import pandas as pd
import pytest

from erp_core.backtesting.returns import (
    build_daily_rf_from_fred,
    compute_cumulative_returns,
    compute_log_returns,
    compute_rolling_returns,
    compute_simple_returns,
)


def test_simple_log_rolling_and_cumulative_returns():
    idx = pd.to_datetime(["2025-01-02", "2025-01-03", "2025-01-06"])
    prices = pd.DataFrame({"AAA": [100.0, 110.0, 121.0]}, index=idx)

    sret = compute_simple_returns(prices)
    assert sret.iloc[1, 0] == pytest.approx(0.10)
    assert sret.iloc[2, 0] == pytest.approx(0.10)

    lret = compute_log_returns(prices)
    assert lret.iloc[1, 0] == pytest.approx(np.log(1.1))

    cum = compute_cumulative_returns(sret)
    assert cum.iloc[2, 0] == pytest.approx(1.21)

    roll = compute_rolling_returns(sret, window=2)
    assert roll.iloc[2, 0] == pytest.approx(0.21)


def test_daily_rf_from_fred_applies_lag_and_compounding():
    idx = pd.to_datetime(["2025-01-02", "2025-01-03"])
    fred = pd.DataFrame({"observation_date": ["2025-01-02", "2025-01-03"], "DTB3": [5.0, 10.0]})
    rf = build_daily_rf_from_fred(fred, idx, rate_col="DTB3")
    # On 2025-01-03, uses 2025-01-02's 5.0% due to 1-day lag
    expected = (1.0 + 0.05) ** (1.0 / 252.0) - 1.0
    assert rf.iloc[1] == pytest.approx(expected)
