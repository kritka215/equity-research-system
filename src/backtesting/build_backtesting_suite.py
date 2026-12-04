"""Master Phase 9 Market Efficiency & Backtesting Engine orchestrator."""

from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.common import (
    ensure_dir,
    load_backtesting_config,
    load_universe_tickers,
    resolve_latest_cached_csv,
)
from erp_core.backtesting.point_in_time import build_point_in_time_panel
from erp_core.backtesting.reporting import build_research_summary
from erp_core.backtesting.returns import compute_simple_returns
from src.backtesting.run_efficiency_analysis import run_efficiency
from src.backtesting.run_factor_research import run_factors
from src.backtesting.run_robustness_audit import run_robustness
from src.backtesting.run_signal_backtests import run_signals


def build_phase9_suite(config_path: str | Path = "config/backtesting.yaml") -> None:
    """Execute the full Phase 9 pipeline and generate all required output tables."""
    cfg = load_backtesting_config(config_path)
    mkt_cfg = cfg.get("market_data", {})
    fund_cfg = cfg.get("fundamentals", {})
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/backtesting"))

    prices_dir = Path(mkt_cfg.get("prices_dir", "data/raw/prices"))
    primary_bm = mkt_cfg.get("primary_benchmark", "_GSPC")
    secondary_bm = mkt_cfg.get("secondary_benchmark", "_IXIC")
    tickers = load_universe_tickers(cfg)

    frames = {sym: pd.read_csv(resolve_latest_cached_csv(prices_dir, sym)) for sym in tickers + [primary_bm, secondary_bm]}
    cal = TradingCalendar.from_dates(frames[primary_bm]["Date"])
    price_panel = cal.align_price_matrix(
        frames,
        price_col=mkt_cfg.get("price_field", "Adj Close"),
        start_date=mkt_cfg.get("start_date"),
        end_date=mkt_cfg.get("end_date"),
    )
    ret_panel = compute_simple_returns(price_panel)

    price_panel[tickers].to_csv(out_dir / "price_panel.csv")
    ret_panel[tickers].to_csv(out_dir / "return_panel.csv")
    ret_panel[[primary_bm, secondary_bm]].to_csv(out_dir / "benchmark_returns.csv")

    canon = pd.read_csv(fund_cfg.get("canonical_panel_path", "data/processed/forensics/universe/raw_canonical_panel.csv"))
    forensic = pd.read_csv(fund_cfg.get("forensic_panel_path", "data/processed/forensics/universe/forensic_panel.csv"))
    prov = pd.read_csv(fund_cfg.get("provenance_path", "data/processed/forensics/data_quality/sec_source_provenance.csv"))
    pit = build_point_in_time_panel(
        canon, forensic, prov, cal, lag_trading_days=int(fund_cfg.get("availability_lag_trading_days", 1))
    )
    pit.to_csv(out_dir / "point_in_time_panel.csv", index=False)

    eff_df = run_efficiency(config_path)
    _, factor_rets, factor_sum = run_factors(config_path)
    _, sig_val = run_signals(config_path)
    _, comp_df = run_robustness(config_path)

    # Save canonical portfolio-level tables required by Phase 9 contract
    factor_rets.to_csv(out_dir / "portfolio_returns.csv", index=False)
    comp_df.to_csv(out_dir / "performance_metrics.csv", index=False)
    if not factor_rets.empty:
        factor_rets[["date", "strategy_id", "turnover"]].to_csv(out_dir / "turnover.csv", index=False)
        factor_rets[["date", "strategy_id", "transaction_cost", "borrow_cost"]].to_csv(
            out_dir / "transaction_costs.csv", index=False
        )

    build_research_summary(tickers, eff_df, factor_sum, sig_val, comp_df, out_dir)
    print(f"[build_backtesting_suite] Phase 9 complete -> {out_dir}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full Phase 9 Market Efficiency & Backtesting suite.")
    parser.add_argument("--config", default="config/backtesting.yaml")
    args = parser.parse_args()
    build_phase9_suite(args.config)


if __name__ == "__main__":
    main()
