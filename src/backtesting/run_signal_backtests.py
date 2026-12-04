"""Run Phase 9 financial & NLP signal predictability tests."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from erp_core.backtesting.calendar import TradingCalendar
from erp_core.backtesting.common import (
    ensure_dir,
    load_backtesting_config,
    load_universe_tickers,
    resolve_latest_cached_csv,
)
from erp_core.backtesting.returns import compute_simple_returns
from erp_core.backtesting.robustness import detect_signal_leakage
from erp_core.backtesting.signals import build_nlp_exploratory_signals, evaluate_signal_ic


def run_signals(config_path: str | Path = "config/backtesting.yaml") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Assemble signal_panel.csv and compute forward-return rank IC validation."""
    cfg = load_backtesting_config(config_path)
    mkt_cfg = cfg.get("market_data", {})
    nlp_cfg = cfg.get("nlp_signals", {})
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/backtesting"))

    prices_dir = Path(mkt_cfg.get("prices_dir", "data/raw/prices"))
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
    ret_panel = compute_simple_returns(adj_panel[tickers])

    factor_scores_path = out_dir / "factor_scores.csv"
    fscores = pd.read_csv(factor_scores_path) if factor_scores_path.exists() else pd.DataFrame()
    sig_parts = []
    if not fscores.empty:
        tmp = fscores[["date", "ticker", "factor_name", "factor_value", "available_date"]].rename(
            columns={"factor_name": "signal_name", "factor_value": "signal_value"}
        )
        sig_parts.append(tmp)

    sent_path = Path(nlp_cfg.get("sentiment_timeline_path", "data/processed/text_intelligence/sentiment_company_timeline.csv"))
    if nlp_cfg.get("enabled", True) and sent_path.exists():
        rebal_dates = pd.DatetimeIndex(
            adj_panel.groupby(adj_panel.index.to_period("M")).apply(lambda g: g.index.max()).values
        )
        nlp_df = build_nlp_exploratory_signals(pd.read_csv(sent_path), cal.sessions, rebal_dates)
        if not nlp_df.empty:
            sig_parts.append(nlp_df)

    signal_panel = pd.concat(sig_parts, ignore_index=True) if sig_parts else pd.DataFrame()
    detect_signal_leakage(signal_panel, ret_panel)
    sig_val = evaluate_signal_ic(signal_panel, ret_panel, forward_days=21)

    signal_panel.to_csv(out_dir / "signal_panel.csv", index=False)
    sig_val.to_csv(out_dir / "signal_validation.csv", index=False)
    print(f"[run_signal_backtests] Validated {len(sig_val)} signals -> {out_dir}")
    return signal_panel, sig_val


if __name__ == "__main__":
    run_signals()
