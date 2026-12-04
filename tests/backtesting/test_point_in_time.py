"""Tests for Phase 9 point-in-time information availability."""

import pandas as pd
import pytest

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.point_in_time import (
    LookAheadLeakageError,
    build_point_in_time_panel,
    get_as_of_fundamentals,
)


def test_point_in_time_availability_uses_filing_date_plus_lag():
    cal = TradingCalendar.from_dates(["2025-02-19", "2025-02-20", "2025-02-21", "2025-02-24"])
    canon = pd.DataFrame(
        [
            {
                "ticker": "TEST",
                "fiscal_year": 2024,
                "period_end": "2024-12-31",
                "filing_date": "2025-02-20",
                "revenue": 1000.0,
            }
        ]
    )
    pit = build_point_in_time_panel(canon, None, None, cal, lag_trading_days=1)
    assert pit.iloc[0]["available_date"] == pd.Timestamp("2025-02-21")

    # Not available on 2025-02-20 (filing_date itself)
    assert get_as_of_fundamentals(pit, "2025-02-20").empty
    # Available on 2025-02-21
    assert len(get_as_of_fundamentals(pit, "2025-02-21")) == 1


def test_rejects_filing_date_before_period_end():
    cal = TradingCalendar.from_dates(["2025-02-19", "2025-02-20"])
    bad = pd.DataFrame(
        [
            {
                "ticker": "BAD",
                "fiscal_year": 2024,
                "period_end": "2025-03-31",
                "filing_date": "2025-02-19",
                "revenue": 100.0,
            }
        ]
    )
    with pytest.raises(LookAheadLeakageError):
        build_point_in_time_panel(bad, None, None, cal)
