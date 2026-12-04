"""Run Phase 9 weak-form market efficiency suite on the 37-company universe and benchmarks."""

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
from erp_core.backtesting.efficiency import run_efficiency_suite
from erp_core.backtesting.returns import compute_simple_returns


def run_efficiency(config_path: str | Path = "config/backtesting.yaml") -> pd.DataFrame:
    """Compute weak-form market efficiency tests for configured tickers and benchmarks."""
    cfg = load_backtesting_config(config_path)
    mkt_cfg = cfg.get("market_data", {})
    eff_cfg = cfg.get("efficiency", {})
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/backtesting"))

    prices_dir = Path(mkt_cfg.get("prices_dir", "data/raw/prices"))
    primary_bm = mkt_cfg.get("primary_benchmark", "_GSPC")
    secondary_bm = mkt_cfg.get("secondary_benchmark", "_IXIC")
    tickers = load_universe_tickers(cfg)
    all_symbols = list(dict.fromkeys(tickers + [primary_bm, secondary_bm]))

    frames = {}
    for sym in all_symbols:
        f = resolve_latest_cached_csv(prices_dir, sym)
        frames[sym] = pd.read_csv(f)

    cal = TradingCalendar.from_dates(frames[primary_bm]["Date"])
    price_panel = cal.align_price_matrix(
        frames,
        price_col=mkt_cfg.get("price_field", "Adj Close"),
        start_date=mkt_cfg.get("start_date"),
        end_date=mkt_cfg.get("end_date"),
    )
    ret_panel = compute_simple_returns(price_panel)

    eff_df = run_efficiency_suite(
        ret_panel,
        lags=eff_cfg.get("lags", [1, 2, 5, 10]),
        vr_periods=eff_cfg.get("variance_ratio_periods", [2, 5, 10, 20]),
        freq_label="D",
        fdr_alpha=float(eff_cfg.get("fdr_alpha", 0.05)),
    )
    eff_df.to_csv(out_dir / "efficiency_tests.csv", index=False)
    print(f"[run_efficiency_analysis] Wrote {len(eff_df)} efficiency test rows to {out_dir / 'efficiency_tests.csv'}")
    return eff_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Run Phase 9 market efficiency analysis.")
    parser.add_argument("--config", default="config/backtesting.yaml")
    args = parser.parse_args()
    run_efficiency(args.config)


if __name__ == "__main__":
    main()
