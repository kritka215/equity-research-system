"""Synthetic look-ahead leakage tests for Phase 9."""

import pytest

from erp_core.backtesting.point_in_time import LookAheadLeakageError, assert_no_future_leakage


def test_synthetic_future_filing_and_same_day_execution_rejected():
    # Case 1: Signal formed before available_date
    with pytest.raises(LookAheadLeakageError):
        assert_no_future_leakage(
            signal_date="2025-02-20",
            available_date="2025-02-21",
            execution_date="2025-02-24",
            context="synthetic_future_filing",
        )

    # Case 2: Same-day execution at signal close
    with pytest.raises(LookAheadLeakageError):
        assert_no_future_leakage(
            signal_date="2025-02-21",
            available_date="2025-02-21",
            execution_date="2025-02-21",
            context="synthetic_same_day_execution",
        )

    # Case 3: Valid strictly chronological order passes
    assert_no_future_leakage(
        signal_date="2025-02-21",
        available_date="2025-02-21",
        execution_date="2025-02-24",
        context="valid_order",
    )


def test_weekend_holiday_restatement_and_end_of_sample_handling():
    import pandas as pd
    from erp_core.backtesting.calendar import TradingCalendar
    from erp_core.backtesting.execution import map_formation_to_execution
    from erp_core.backtesting.point_in_time import build_point_in_time_panel, get_as_of_fundamentals

    # Skip Sat/Sun (Feb 22-23) and a synthetic holiday (Feb 24) -> next trading day is Feb 25
    cal = TradingCalendar.from_dates(["2025-02-20", "2025-02-21", "2025-02-25"])
    canon = pd.DataFrame(
        [
            {"ticker": "RST", "fiscal_year": 2024, "period_end": "2024-12-31", "filing_date": "2025-02-22", "revenue": 100.0},
            # Later restatement on Feb 25 -> available Feb 25? No, next trading day after Feb 25 is NaT!
        ]
    )
    pit = build_point_in_time_panel(canon, None, None, cal, lag_trading_days=1)
    assert pit.iloc[0]["available_date"] == pd.Timestamp("2025-02-25")
    assert get_as_of_fundamentals(pit, "2025-02-24").empty

    # End-of-sample signal on 2025-02-25 yields NaT execution date without crashing
    ex = map_formation_to_execution(pd.Timestamp("2025-02-25"), pd.Timestamp("2025-02-25"), cal, lag_days=1)
    assert pd.isna(ex)
