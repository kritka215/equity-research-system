"""Tests for Phase 9 execution timing and transaction costs."""

import pandas as pd
import pytest

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.execution import compute_trade_turnover_and_cost, map_formation_to_execution
from erp_core.backtesting.point_in_time import LookAheadLeakageError


def test_execution_lag_and_turnover_cost():
    cal = TradingCalendar.from_dates(["2024-01-30", "2024-01-31", "2024-02-01"])
    ex = map_formation_to_execution(pd.Timestamp("2024-01-31"), pd.Timestamp("2024-01-31"), cal, lag_days=1)
    assert ex == pd.Timestamp("2024-02-01")

    with pytest.raises(LookAheadLeakageError):
        map_formation_to_execution(pd.Timestamp("2024-01-30"), pd.Timestamp("2024-01-31"), cal, lag_days=1)

    turn, cost, trades = compute_trade_turnover_and_cost({"A": 1.0}, {"B": 1.0}, one_way_cost_bps=10.0)
    assert turn == pytest.approx(1.0)
    # 2.0 gross traded * 10 bps = 20 bps round-trip
    assert cost == pytest.approx(0.0020)
    assert len(trades) == 2
