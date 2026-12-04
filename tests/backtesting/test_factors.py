"""Tests for Phase 9 point-in-time factor research."""

import pandas as pd
import pytest

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.factors import assign_quantile_buckets, compute_price_factors
from erp_core.backtesting.returns import compute_simple_returns


def test_tercile_sorting_and_ten_decile_prohibition():
    dates = pd.bdate_range("2024-01-01", periods=270)
    cal = TradingCalendar.from_dates(dates)
    prices = pd.DataFrame({f"T{i:02d}": [100.0 + i * 0.1 * t for t in range(len(dates))] for i in range(12)}, index=dates)
    rets = compute_simple_returns(prices)
    rebal = pd.DatetimeIndex([dates[-1]])
    pf = compute_price_factors(prices, rets, rebal)
    assert not pf.empty

    terciles = assign_quantile_buckets(pf, n_buckets=3, min_eligible=9)
    assert set(terciles["bucket"].dropna().unique()) == {1.0, 2.0, 3.0}

    with pytest.raises(ValueError):
        assign_quantile_buckets(pf, n_buckets=10, min_eligible=9)


def test_value_earnings_yield_split_adjusted_market_cap():
    from erp_core.backtesting.factors import compute_fundamental_factors

    dt = pd.Timestamp("2025-03-03")
    # Split-adjusted Close = $12.99, historical shares = 620.0, cum_split_factor = 40.0
    # True market cap = 12.99 * 620.0 * 40.0 = 322,152.0; NI = 16,107.6 -> EY = 0.05
    pit = pd.DataFrame(
        [
            {
                "ticker": "NVDA_SYN",
                "fiscal_year": 2021,
                "period_end": "2021-01-31",
                "available_date": pd.Timestamp("2021-02-27"),
                "net_income_continuing": 16107.6,
                "total_assets": 28791.0,
                "shares_ending": 620.0,
                "shares_diluted": 628.0,
                "cum_split_factor": 40.0,
                "f_score_total": 7.0,
                "accrual_ratio": -0.02,
            }
        ]
    )
    unadj_close = pd.DataFrame({"NVDA_SYN": [12.99]}, index=[dt])
    res = compute_fundamental_factors(pit, unadj_close, pd.DatetimeIndex([dt]))
    ey_row = res[res["factor_name"] == "value_earnings_yield"].iloc[0]
    assert ey_row["factor_value"] == pytest.approx(0.05, rel=1e-4)
