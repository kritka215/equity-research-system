"""Chronological drifting-weight backtesting engine with explicit execution lag and cost logging."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.execution import (
    ExecutionAssumptions,
    compute_trade_turnover_and_cost,
    map_formation_to_execution,
)


@dataclass
class BacktestResult:
    """Structured outputs of a single backtest run."""

    strategy_id: str
    returns_df: pd.DataFrame
    holdings_df: pd.DataFrame
    trade_log_df: pd.DataFrame


def run_backtest(
    strategy_id: str,
    target_weights_by_formation: dict[pd.Timestamp, dict[str, float]],
    available_dates_by_formation: dict[pd.Timestamp, pd.Timestamp],
    ret_panel: pd.DataFrame,
    calendar: TradingCalendar,
    assumptions: ExecutionAssumptions | None = None,
    mode: str = "long_only",
) -> BacktestResult:
    """Simulate chronological portfolio returns with t+1 execution, drifting weights, and trade logs."""
    assump = assumptions or ExecutionAssumptions()

    # Map each formation_date -> strictly future execution_date
    exec_schedule: dict[pd.Timestamp, tuple[pd.Timestamp, dict[str, float]]] = {}
    for f_dt, w_map in sorted(target_weights_by_formation.items()):
        avail_dt = available_dates_by_formation.get(f_dt, f_dt)
        ex_dt = map_formation_to_execution(
            formation_date=f_dt,
            available_date=avail_dt,
            calendar=calendar,
            lag_days=assump.signal_to_execution_lag_days,
            context=strategy_id,
        )
        if pd.notna(ex_dt) and ex_dt in ret_panel.index:
            exec_schedule[ex_dt] = (f_dt, w_map)

    if not exec_schedule:
        empty_ret = pd.DataFrame(columns=["date", "strategy_id", "gross_return", "net_return", "turnover", "transaction_cost", "borrow_cost", "gross_exposure", "net_exposure"])
        return BacktestResult(strategy_id, empty_ret, pd.DataFrame(), pd.DataFrame())

    first_exec = min(exec_schedule.keys())
    sim_dates = ret_panel.index[ret_panel.index >= first_exec]

    curr_weights: dict[str, float] = {}
    ret_rows: list[dict[str, Any]] = []
    hold_rows: list[dict[str, Any]] = []
    trade_rows: list[dict[str, Any]] = []

    for dt in sim_dates:
        day_turnover = 0.0
        day_tx_cost = 0.0

        # Execute rebalance at start of session if scheduled on dt
        if dt in exec_schedule:
            f_dt, new_w = exec_schedule[dt]
            day_turnover, day_tx_cost, trades = compute_trade_turnover_and_cost(
                curr_weights, new_w, assump.one_way_cost_bps
            )
            for tr in trades:
                trade_rows.append(
                    {
                        "strategy_id": strategy_id,
                        "formation_date": f_dt,
                        "execution_date": dt,
                        **tr,
                    }
                )
            curr_weights = dict(new_w)
            for t, w in curr_weights.items():
                hold_rows.append(
                    {
                        "strategy_id": strategy_id,
                        "date": dt,
                        "ticker": t,
                        "weight": w,
                    }
                )

        # Compute daily gross return from held weights
        day_rets = ret_panel.loc[dt]
        gross_ret = 0.0
        long_exp = 0.0
        short_exp = 0.0
        next_weights: dict[str, float] = {}

        for t, w in curr_weights.items():
            r_t = float(day_rets[t]) if (t in day_rets.index and pd.notna(day_rets[t])) else 0.0
            gross_ret += w * r_t
            if w > 0:
                long_exp += w
            elif w < 0:
                short_exp += abs(w)
            next_weights[t] = w * (1.0 + r_t)

        # Normalize drifted weights
        denom = 1.0 + gross_ret
        if abs(denom) > 1e-9:
            curr_weights = {t: w / denom for t, w in next_weights.items() if abs(w) > 1e-10}

        borrow_cost = short_exp * (assump.short_borrow_annual_bps / 10_000.0) / 252.0 if mode == "long_short" else 0.0
        net_ret = gross_ret - day_tx_cost - borrow_cost

        ret_rows.append(
            {
                "date": dt,
                "strategy_id": strategy_id,
                "gross_return": gross_ret,
                "net_return": net_ret,
                "turnover": day_turnover,
                "transaction_cost": day_tx_cost,
                "borrow_cost": borrow_cost,
                "gross_exposure": long_exp + short_exp,
                "net_exposure": long_exp - short_exp,
            }
        )

    return BacktestResult(
        strategy_id=strategy_id,
        returns_df=pd.DataFrame(ret_rows),
        holdings_df=pd.DataFrame(hold_rows),
        trade_log_df=pd.DataFrame(trade_rows),
    )
