"""Execution timing, transaction cost, and short-borrow accounting for Phase 9."""

from __future__ import annotations

from dataclasses import dataclass
import pandas as pd

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.point_in_time import assert_no_future_leakage


@dataclass(frozen=True)
class ExecutionAssumptions:
    """Explicitly parameterized execution and cost assumptions."""

    signal_to_execution_lag_days: int = 1
    one_way_cost_bps: float = 10.0
    short_borrow_annual_bps: float = 100.0
    cost_label: str = "estimated_bps_tier"


def map_formation_to_execution(
    formation_date: pd.Timestamp,
    available_date: pd.Timestamp,
    calendar: TradingCalendar,
    lag_days: int = 1,
    context: str = "",
) -> pd.Timestamp:
    """Map signal formation_date to strictly subsequent execution_date with anti-leakage guard."""
    exec_date = calendar.next_trading_day(formation_date, steps=lag_days)
    assert_no_future_leakage(
        signal_date=formation_date,
        available_date=available_date,
        execution_date=None if pd.isna(exec_date) else exec_date,
        context=context,
    )
    return exec_date


def compute_trade_turnover_and_cost(
    prev_weights: dict[str, float],
    new_weights: dict[str, float],
    one_way_cost_bps: float,
) -> tuple[float, float, list[dict]]:
    """Compute exact traded weight delta, one-way turnover, and transaction cost."""
    all_tickers = sorted(set(prev_weights) | set(new_weights))
    trades: list[dict] = []
    gross_traded = 0.0
    for t in all_tickers:
        w0 = float(prev_weights.get(t, 0.0))
        w1 = float(new_weights.get(t, 0.0))
        dw = w1 - w0
        if abs(dw) > 1e-10:
            gross_traded += abs(dw)
            cost = abs(dw) * (one_way_cost_bps / 10_000.0)
            trades.append(
                {
                    "ticker": t,
                    "prev_weight": w0,
                    "new_weight": w1,
                    "weight_change": dw,
                    "trade_cost": cost,
                }
            )
    # One-way turnover = 0.5 * sum(|dw|) when fully invested, or sum(|dw|)/2
    one_way_turnover = 0.5 * gross_traded
    total_cost = gross_traded * (one_way_cost_bps / 10_000.0)
    return one_way_turnover, total_cost, trades
