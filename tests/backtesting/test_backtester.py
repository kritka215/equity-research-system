"""Tests for Phase 9 chronological drifting-weight backtester."""

import pandas as pd
import pytest

from erp_core.backtesting.backtester import run_backtest
from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.execution import ExecutionAssumptions


def test_backtester_executes_at_t_plus_1_and_deducts_costs():
    dates = pd.to_datetime(["2024-01-02", "2024-01-03", "2024-01-04"])
    cal = TradingCalendar.from_dates(dates)
    rets = pd.DataFrame({"A": [0.05, 0.10, -0.02]}, index=dates)
    f_dt = pd.Timestamp("2024-01-02")
    res = run_backtest(
        "test_strat",
        {f_dt: {"A": 1.0}},
        {f_dt: f_dt},
        rets,
        cal,
        ExecutionAssumptions(signal_to_execution_lag_days=1, one_way_cost_bps=10.0),
    )
    # Executes on 2024-01-03, so 2024-01-02 return (0.05) is NOT captured!
    assert res.returns_df["date"].iloc[0] == pd.Timestamp("2024-01-03")
    assert res.returns_df["gross_return"].iloc[0] == pytest.approx(0.10)
    assert res.returns_df["net_return"].iloc[0] == pytest.approx(0.10 - 0.0010)
    assert len(res.trade_log_df) == 1
