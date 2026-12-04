"""Run Phase 9 IS/OOS, transaction-cost sensitivity, survivorship stress, and classification audit."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.common import (
    ensure_dir,
    load_backtesting_config,
    resolve_latest_cached_csv,
)
from erp_core.backtesting.evaluation import evaluate_strategy_performance
from erp_core.backtesting.returns import build_daily_rf_from_fred, compute_simple_returns
from erp_core.backtesting.robustness import (
    apply_survivorship_haircut,
    classify_strategy,
    run_cost_sensitivity_on_returns,
    split_is_oos,
)
from erp_core.macro import benjamini_hochberg


def run_robustness(config_path: str | Path = "config/backtesting.yaml") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Run IS/OOS split, cost sensitivity, survivorship stress, and BH-FDR classification."""
    cfg = load_backtesting_config(config_path)
    mkt_cfg = cfg.get("market_data", {})
    bt_cfg = cfg.get("backtest", {})
    exec_cfg = cfg.get("execution", {})
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/backtesting"))

    prices_dir = Path(mkt_cfg.get("prices_dir", "data/raw/prices"))
    macro_dir = Path(mkt_cfg.get("macro_dir", "data/raw/macro"))
    primary_bm = mkt_cfg.get("primary_benchmark", "_GSPC")

    bm_df = pd.read_csv(resolve_latest_cached_csv(prices_dir, primary_bm))
    cal = TradingCalendar.from_dates(bm_df["Date"])
    bm_panel = cal.align_price_matrix(
        {primary_bm: bm_df},
        price_col=mkt_cfg.get("price_field", "Adj Close"),
        start_date=mkt_cfg.get("start_date"),
        end_date=mkt_cfg.get("end_date"),
    )
    bm_ret = compute_simple_returns(bm_panel)[primary_bm]
    rf_file = resolve_latest_cached_csv(macro_dir, mkt_cfg.get("risk_free_series", "DTB3"))
    rf_daily = build_daily_rf_from_fred(pd.read_csv(rf_file), bm_panel.index, mkt_cfg.get("risk_free_series", "DTB3"))

    port_rets = pd.read_csv(out_dir / "factor_portfolio_returns.csv")
    holds_path = out_dir / "portfolio_holdings.csv"
    holds_df = pd.read_csv(holds_path) if holds_path.exists() else pd.DataFrame()
    cost_tiers = [float(x) for x in exec_cfg.get("cost_sensitivity_bps", [0.0, 10.0, 25.0, 50.0])]
    is_end = str(bt_cfg.get("in_sample_end", "2022-12-31"))
    oos_start = str(bt_cfg.get("out_of_sample_start", "2023-01-01"))

    cost_rows: list[dict[str, Any]] = []
    comp_rows: list[dict[str, Any]] = []

    for sid, grp in port_rets.groupby("strategy_id"):
        g = grp.copy()
        g["date"] = pd.to_datetime(g["date"])
        g_idx = g.set_index("date")

        full_ev = evaluate_strategy_performance(g_idx["net_return"], bm_ret, rf_daily, g_idx["turnover"])
        is_df, oos_df = split_is_oos(g, is_end=is_end, oos_start=oos_start)
        is_ev = evaluate_strategy_performance(is_df.set_index("date")["net_return"], bm_ret, rf_daily) if not is_df.empty else {}
        oos_ev = evaluate_strategy_performance(oos_df.set_index("date")["net_return"], bm_ret, rf_daily) if not oos_df.empty else {}

        sweep = run_cost_sensitivity_on_returns(g, cost_tiers, bm_ret, rf_daily)
        cost_rows.extend(sweep)
        sharpe_50 = next((r["sharpe"] for r in sweep if r["cost_bps"] == 50.0), np.nan)

        surv_r = apply_survivorship_haircut(g_idx["net_return"], annual_haircut_bps=200.0)
        surv_ev = evaluate_strategy_performance(surv_r, bm_ret, rf_daily)

        top_ticker = None
        top_ticker_freq = np.nan
        if not holds_df.empty:
            sh = holds_df[holds_df["strategy_id"] == sid]
            if not sh.empty:
                n_rebals = max(int(sh["date"].nunique()), 1)
                counts = sh.groupby("ticker")["date"].nunique().sort_values(ascending=False)
                top_ticker = str(counts.index[0])
                top_ticker_freq = float(counts.iloc[0] / n_rebals)

        comp_rows.append(
            {
                "strategy_id": sid,
                "observations": full_ev.get("observations"),
                "net_cagr": full_ev.get("cagr"),
                "net_sharpe": full_ev.get("sharpe"),
                "sharpe_ci95_low": full_ev.get("sharpe_ci95_low"),
                "sharpe_ci95_high": full_ev.get("sharpe_ci95_high"),
                "max_drawdown": full_ev.get("max_drawdown"),
                "beta": full_ev.get("beta"),
                "information_ratio": full_ev.get("information_ratio"),
                "alpha_ann": full_ev.get("alpha_ann"),
                "alpha_ci95_low": full_ev.get("alpha_ci95_low"),
                "alpha_ci95_high": full_ev.get("alpha_ci95_high"),
                "alpha_nw_pvalue": full_ev.get("alpha_nw_pvalue"),
                "is_sharpe": is_ev.get("sharpe"),
                "is_alpha_ann": is_ev.get("alpha_ann"),
                "is_alpha_nw_pvalue": is_ev.get("alpha_nw_pvalue"),
                "oos_sharpe": oos_ev.get("sharpe"),
                "oos_alpha_ann": oos_ev.get("alpha_ann"),
                "oos_alpha_ci95_low": oos_ev.get("alpha_ci95_low"),
                "oos_alpha_ci95_high": oos_ev.get("alpha_ci95_high"),
                "oos_alpha_nw_pvalue": oos_ev.get("alpha_nw_pvalue"),
                "cost_50bps_sharpe": sharpe_50,
                "survivorship_200bps_haircut_cagr": surv_ev.get("cagr"),
                "annualized_turnover": full_ev.get("annualized_turnover"),
                "top_held_ticker": top_ticker,
                "top_held_ticker_rebal_freq": top_ticker_freq,
            }
        )

    comp_df = pd.DataFrame(comp_rows)
    if not comp_df.empty:
        valid_p = comp_df["alpha_nw_pvalue"].notna()
        comp_df["bh_q_value"] = np.nan
        if valid_p.any():
            comp_df.loc[valid_p, "bh_q_value"] = benjamini_hochberg(comp_df.loc[valid_p, "alpha_nw_pvalue"].to_numpy())
        valid_oos_p = comp_df["oos_alpha_nw_pvalue"].notna()
        comp_df["oos_bh_q_value"] = np.nan
        if valid_oos_p.any():
            comp_df.loc[valid_oos_p, "oos_bh_q_value"] = benjamini_hochberg(
                comp_df.loc[valid_oos_p, "oos_alpha_nw_pvalue"].to_numpy()
            )
        comp_df["classification"] = comp_df.apply(
            lambda r: classify_strategy(
                int(r["observations"] or 0),
                float(r["net_cagr"]) if pd.notna(r["net_cagr"]) else np.nan,
                float(r["net_sharpe"]) if pd.notna(r["net_sharpe"]) else np.nan,
                float(r["alpha_ann"]) if pd.notna(r["alpha_ann"]) else np.nan,
                float(r["bh_q_value"]) if pd.notna(r["bh_q_value"]) else np.nan,
                float(r["oos_sharpe"]) if pd.notna(r["oos_sharpe"]) else np.nan,
                float(r["cost_50bps_sharpe"]) if pd.notna(r["cost_50bps_sharpe"]) else np.nan,
                alpha_nw_pvalue=float(r["alpha_nw_pvalue"]) if pd.notna(r["alpha_nw_pvalue"]) else None,
                oos_alpha_ann=float(r["oos_alpha_ann"]) if pd.notna(r["oos_alpha_ann"]) else None,
                oos_bh_q_value=float(r["oos_bh_q_value"]) if pd.notna(r["oos_bh_q_value"]) else None,
            ),
            axis=1,
        )

    rob_df = pd.DataFrame(cost_rows)
    rob_df.to_csv(out_dir / "robustness_results.csv", index=False)
    comp_df.to_csv(out_dir / "strategy_comparison.csv", index=False)
    print(f"[run_robustness_audit] Evaluated {len(comp_df)} strategies across {len(cost_tiers)} cost tiers -> {out_dir}")
    return rob_df, comp_df


if __name__ == "__main__":
    run_robustness()
