"""In-sample/out-of-sample, cost sensitivity, survivorship stress, and strategy classification."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from erp_core.backtesting.evaluation import evaluate_strategy_performance
from erp_core.backtesting.point_in_time import LookAheadLeakageError


def split_is_oos(
    returns_df: pd.DataFrame,
    is_end: str = "2022-12-31",
    oos_start: str = "2023-01-01",
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Chronologically split backtest returns into In-Sample and Out-of-Sample with overlap guard."""
    if pd.Timestamp(oos_start) <= pd.Timestamp(is_end):
        raise LookAheadLeakageError(
            f"OOS start ({oos_start}) must be strictly after IS end ({is_end})."
        )
    dt_col = pd.to_datetime(returns_df["date"])
    is_df = returns_df[dt_col <= pd.Timestamp(is_end)].copy()
    oos_df = returns_df[dt_col >= pd.Timestamp(oos_start)].copy()
    return is_df, oos_df


def run_cost_sensitivity_on_returns(
    returns_df: pd.DataFrame,
    cost_bps_tiers: list[float],
    benchmark_returns: pd.Series,
    rf_daily: pd.Series,
) -> list[dict[str, Any]]:
    """Evaluate net performance across explicit one-way bps cost tiers."""
    rows: list[dict[str, Any]] = []
    if returns_df.empty:
        return rows
    df = returns_df.copy()
    df["date"] = pd.to_datetime(df["date"])
    df = df.set_index("date")

    for bps in cost_bps_tiers:
        # In run_backtest, transaction_cost = gross_traded * base_bps / 10000 = 2 * turnover * base_bps / 10000
        tx = 2.0 * df["turnover"] * (bps / 10_000.0)
        net_r = df["gross_return"] - tx - df["borrow_cost"]
        m = evaluate_strategy_performance(net_r, benchmark_returns, rf_daily, df["turnover"])
        rows.append(
            {
                "strategy_id": str(df["strategy_id"].iloc[0]),
                "cost_bps": float(bps),
                "cagr": m.get("cagr"),
                "sharpe": m.get("sharpe"),
                "max_drawdown": m.get("max_drawdown"),
                "alpha_ann": m.get("alpha_ann"),
                "alpha_nw_pvalue": m.get("alpha_nw_pvalue"),
                "annualized_turnover": m.get("annualized_turnover"),
            }
        )
    return rows


def apply_survivorship_haircut(returns: pd.Series, annual_haircut_bps: float = 200.0) -> pd.Series:
    """Apply an explicit parametric sensitivity haircut (not a historical delisting correction)."""
    daily_drag = (annual_haircut_bps / 10_000.0) / 252.0
    return returns - daily_drag


def detect_signal_leakage(
    signal_panel: pd.DataFrame,
    ret_panel: pd.DataFrame,
    max_same_day_corr: float = 0.70,
) -> None:
    """Raise LookAheadLeakageError if any signal violates available_date or exhibits same-day return leakage."""
    if signal_panel.empty:
        return
    if "available_date" in signal_panel.columns:
        bad = signal_panel[pd.to_datetime(signal_panel["date"]) < pd.to_datetime(signal_panel["available_date"])]
        if not bad.empty:
            raise LookAheadLeakageError(
                f"Detected {len(bad)} signal rows where date < available_date."
            )

    val_col = "signal_value" if "signal_value" in signal_panel.columns else "factor_value"
    sig_col = "signal_name" if "signal_name" in signal_panel.columns else "factor_name"
    for sname, sgrp in signal_panel.groupby(sig_col):
        merged = sgrp[["date", "ticker", val_col]].dropna().copy()
        if len(merged) < 30:
            continue
        # Check correlation with strictly NEXT-day return (t+1) which should not be near 1.0 unless leaked
        next_rets = ret_panel.shift(-1)
        vals = []
        rets = []
        for _, r in merged.iterrows():
            dt = pd.Timestamp(r["date"])
            t = r["ticker"]
            if dt in next_rets.index and t in next_rets.columns and pd.notna(next_rets.loc[dt, t]):
                vals.append(float(r[val_col]))
                rets.append(float(next_rets.loc[dt, t]))
        if len(vals) >= 30:
            corr = float(np.corrcoef(vals, rets)[0, 1])
            if abs(corr) > max_same_day_corr:
                raise LookAheadLeakageError(
                    f"Suspicious next-day return correlation ({corr:.3f}) in signal '{sname}' indicates future leakage."
                )


def classify_strategy(
    observations: int,
    net_cagr: float,
    net_sharpe: float,
    alpha_ann: float,
    bh_q_value: float,
    oos_sharpe: float,
    cost_50bps_sharpe: float,
    alpha_nw_pvalue: float | None = None,
    oos_alpha_ann: float | None = None,
    oos_bh_q_value: float | None = None,
    is_exploratory_only: bool = False,
) -> str:
    """Assign an explicit classification requiring independent OOS BH-FDR alpha for out_of_sample_supported."""
    if observations < 126 or pd.isna(net_sharpe):
        return "insufficient_data"
    if is_exploratory_only:
        return "exploratory"

    oos_sig = (
        oos_bh_q_value is not None
        and pd.notna(oos_bh_q_value)
        and oos_bh_q_value < 0.05
        and oos_alpha_ann is not None
        and pd.notna(oos_alpha_ann)
        and oos_alpha_ann > 0
    )
    full_sig = pd.notna(bh_q_value) and bh_q_value < 0.05 and pd.notna(alpha_ann) and alpha_ann > 0

    if oos_sig and pd.notna(oos_sharpe) and oos_sharpe > 0.30 and pd.notna(cost_50bps_sharpe) and cost_50bps_sharpe > 0.30:
        return "out_of_sample_supported"
    if full_sig:
        if pd.notna(cost_50bps_sharpe) and cost_50bps_sharpe > 0.30:
            return "cost_robust"
        if net_cagr > 0 and net_sharpe > 0.30:
            return "economically_meaningful"
        return "statistically_supported"
    if (
        alpha_nw_pvalue is not None
        and pd.notna(alpha_nw_pvalue)
        and alpha_nw_pvalue < 0.10
        and pd.notna(alpha_ann)
        and alpha_ann > 0
        and pd.notna(oos_sharpe)
        and oos_sharpe > 0.30
    ):
        return "exploratory"
    return "not_supported"
