"""Run Phase 9 cross-sectional factor research on point-in-time prices and fundamentals."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.backtesting.backtester import run_backtest
from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.common import (
    ensure_dir,
    load_backtesting_config,
    load_universe_tickers,
    resolve_latest_cached_csv,
)
from erp_core.backtesting.evaluation import evaluate_strategy_performance
from erp_core.backtesting.execution import ExecutionAssumptions
from erp_core.backtesting.factors import (
    FACTOR_REGISTRY,
    assign_quantile_buckets,
    compute_fundamental_factors,
    compute_price_factors,
)
from erp_core.backtesting.point_in_time import build_point_in_time_panel
from erp_core.backtesting.portfolio import build_target_weights_by_date
from erp_core.backtesting.returns import build_daily_rf_from_fred, compute_simple_returns


def run_factors(config_path: str | Path = "config/backtesting.yaml") -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Compute factor scores, tercile long-only/long-short backtests, and factor summaries."""
    cfg = load_backtesting_config(config_path)
    mkt_cfg = cfg.get("market_data", {})
    fund_cfg = cfg.get("fundamentals", {})
    exec_cfg = cfg.get("execution", {})
    bt_cfg = cfg.get("backtest", {})
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/backtesting"))

    prices_dir = Path(mkt_cfg.get("prices_dir", "data/raw/prices"))
    macro_dir = Path(mkt_cfg.get("macro_dir", "data/raw/macro"))
    primary_bm = mkt_cfg.get("primary_benchmark", "_GSPC")
    tickers = load_universe_tickers(cfg)

    frames = {sym: pd.read_csv(resolve_latest_cached_csv(prices_dir, sym)) for sym in tickers + [primary_bm]}
    cal = TradingCalendar.from_dates(frames[primary_bm]["Date"])
    adj_panel = cal.align_price_matrix(
        frames,
        price_col=mkt_cfg.get("price_field", "Adj Close"),
        start_date=mkt_cfg.get("start_date"),
        end_date=mkt_cfg.get("end_date"),
    )
    close_panel = cal.align_price_matrix(
        frames,
        price_col="Close",
        start_date=mkt_cfg.get("start_date"),
        end_date=mkt_cfg.get("end_date"),
    )
    eq_adj = adj_panel[tickers]
    eq_close = close_panel[tickers]
    ret_panel = compute_simple_returns(eq_adj)
    bm_ret = compute_simple_returns(adj_panel[[primary_bm]])[primary_bm]

    rf_file = resolve_latest_cached_csv(macro_dir, mkt_cfg.get("risk_free_series", "DTB3"))
    rf_daily = build_daily_rf_from_fred(pd.read_csv(rf_file), adj_panel.index, mkt_cfg.get("risk_free_series", "DTB3"))

    canon = pd.read_csv(fund_cfg.get("canonical_panel_path", "data/processed/forensics/universe/raw_canonical_panel.csv"))
    forensic = pd.read_csv(fund_cfg.get("forensic_panel_path", "data/processed/forensics/universe/forensic_panel.csv"))
    prov = pd.read_csv(fund_cfg.get("provenance_path", "data/processed/forensics/data_quality/sec_source_provenance.csv"))
    pit = build_point_in_time_panel(
        canon, forensic, prov, cal, lag_trading_days=int(fund_cfg.get("availability_lag_trading_days", 1))
    )

    # Monthly rebalance dates = last trading day of each month
    rebal_dates = pd.DatetimeIndex(
        eq_adj.groupby(eq_adj.index.to_period("M")).apply(lambda g: g.index.max()).values
    )

    p_factors = compute_price_factors(eq_adj, ret_panel, rebal_dates)
    f_factors = compute_fundamental_factors(pit, eq_close, rebal_dates)
    all_scores = pd.concat([p_factors, f_factors], ignore_index=True)

    bucketed = assign_quantile_buckets(
        all_scores,
        n_buckets=int(bt_cfg.get("sort_buckets", 3)),
        min_eligible=int(bt_cfg.get("min_eligible_securities", 9)),
    )

    assump = ExecutionAssumptions(
        signal_to_execution_lag_days=int(exec_cfg.get("signal_to_execution_lag_days", 1)),
        one_way_cost_bps=float(exec_cfg.get("base_cost_bps", 10.0)),
        short_borrow_annual_bps=float(exec_cfg.get("short_borrow_annual_bps", 100.0)),
    )
    max_w = float(exec_cfg.get("max_position_weight", 0.25))

    port_rets = []
    port_holds = []
    port_trades = []
    summary_rows = []
    for fname, fgrp in bucketed.groupby("factor_name"):
        avail_map = (
            fgrp.dropna(subset=["bucket"])
            .groupby("date")["available_date"]
            .max()
            .to_dict()
        )
        avail_map = {pd.Timestamp(k).normalize(): pd.Timestamp(v).normalize() for k, v in avail_map.items()}
        for mode in ("long_only", "long_short"):
            sid = f"{fname}__{mode}"
            targets = build_target_weights_by_date(fgrp, mode=mode, weight_scheme="equal", max_weight=max_w)
            res = run_backtest(sid, targets, avail_map, ret_panel, cal, assump, mode=mode)
            if res.returns_df.empty:
                continue
            port_rets.append(res.returns_df)
            if not res.holdings_df.empty:
                port_holds.append(res.holdings_df)
            if not res.trade_log_df.empty:
                port_trades.append(res.trade_log_df)
            r_df = res.returns_df.set_index("date")
            ev = evaluate_strategy_performance(r_df["net_return"], bm_ret, rf_daily, r_df["turnover"])
            ev_gross = evaluate_strategy_performance(r_df["gross_return"], bm_ret, rf_daily, r_df["turnover"])
            spec = FACTOR_REGISTRY.get(fname)
            summary_rows.append(
                {
                    "strategy_id": sid,
                    "factor_name": fname,
                    "family": spec.family if spec else "Factor",
                    "mode": mode,
                    "hypothetical_short_disclaimer": "hypothetical_borrow_cost" if mode == "long_short" else "long_only",
                    "gross_cagr": ev_gross.get("cagr"),
                    "net_cagr": ev.get("cagr"),
                    "net_sharpe": ev.get("sharpe"),
                    "net_sortino": ev.get("sortino"),
                    "max_drawdown": ev.get("max_drawdown"),
                    "alpha_ann": ev.get("alpha_ann"),
                    "alpha_nw_pvalue": ev.get("alpha_nw_pvalue"),
                    "beta": ev.get("beta"),
                    "annualized_turnover": ev.get("annualized_turnover"),
                    "observations": ev.get("observations"),
                }
            )

    factor_ret_df = pd.concat(port_rets, ignore_index=True) if port_rets else pd.DataFrame()
    factor_hold_df = pd.concat(port_holds, ignore_index=True) if port_holds else pd.DataFrame()
    factor_trade_df = pd.concat(port_trades, ignore_index=True) if port_trades else pd.DataFrame()
    factor_sum_df = pd.DataFrame(summary_rows)

    bucketed.to_csv(out_dir / "factor_scores.csv", index=False)
    factor_ret_df.to_csv(out_dir / "factor_portfolio_returns.csv", index=False)
    factor_hold_df.to_csv(out_dir / "portfolio_holdings.csv", index=False)
    factor_trade_df.to_csv(out_dir / "trade_log.csv", index=False)
    factor_sum_df.to_csv(out_dir / "factor_summary.csv", index=False)
    print(f"[run_factor_research] Wrote {len(factor_sum_df)} factor strategies -> {out_dir}")
    return bucketed, factor_ret_df, factor_sum_df


if __name__ == "__main__":
    run_factors()
