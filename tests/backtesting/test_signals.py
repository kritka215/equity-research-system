"""Tests for Phase 9 signal registry and IC validation."""

import numpy as np
import pandas as pd

from erp_core.backtesting.signals import evaluate_signal_ic


def test_signal_ic_recovers_positive_predictive_signal():
    dates = pd.bdate_range("2024-01-01", periods=90)
    rng = np.random.default_rng(11)
    # Create 10 tickers where signal on day 10 predicts next 21d return
    rets = pd.DataFrame(rng.normal(0.0, 0.005, size=(90, 10)), index=dates, columns=[f"S{i}" for i in range(10)])
    # Inject predictable drift in days 12..33 proportional to i
    for i in range(10):
        rets.iloc[12:34, i] += i * 0.002

    sig_rows = []
    for dt in [dates[10], dates[20], dates[30]]:
        for i in range(10):
            sig_rows.append({"date": dt, "ticker": f"S{i}", "signal_name": "test_sig", "signal_value": float(i)})
    sig_df = pd.DataFrame(sig_rows)
    ic = evaluate_signal_ic(sig_df, rets, forward_days=21)
    assert ic.iloc[0]["mean_rank_ic"] > 0.3
