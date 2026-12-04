"""Tests for Phase 9 TradingCalendar."""

import pandas as pd
import pytest

from erp_core.backtesting.calendar import TradingCalendar


def test_trading_calendar_next_trading_day_and_alignment():
    # Weekdays only (skip Sat 2025-02-22, Sun 2025-02-23)
    dates = pd.to_datetime(["2025-02-20", "2025-02-21", "2025-02-24", "2025-02-25"])
    cal = TradingCalendar.from_dates(dates)

    assert cal.is_trading_day("2025-02-21")
    assert not cal.is_trading_day("2025-02-22")
    # Friday filing -> Monday next trading day
    assert cal.next_trading_day("2025-02-21", steps=1) == pd.Timestamp("2025-02-24")
    # Saturday filing -> Monday next trading day
    assert cal.next_trading_day("2025-02-22", steps=1) == pd.Timestamp("2025-02-24")

    # Missing price on 2025-02-24 must remain NaN (no silent forward-fill)
    p = pd.DataFrame({"Date": ["2025-02-20", "2025-02-21", "2025-02-25"], "Adj Close": [100.0, 102.0, 105.0]})
    aligned = cal.align_price_matrix({"AAA": p})
    assert pd.isna(aligned.loc[pd.Timestamp("2025-02-24"), "AAA"])
