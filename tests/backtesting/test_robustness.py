"""Tests for Phase 9 IS/OOS separation, cost sweeps, and synthetic leakage detector."""

import numpy as np
import pandas as pd
import pytest

from erp_core.backtesting.point_in_time import LookAheadLeakageError
from erp_core.backtesting.robustness import detect_signal_leakage, split_is_oos


def test_is_oos_split_and_synthetic_future_return_leakage_detector():
    dates = pd.bdate_range("2022-01-01", periods=400)
    df = pd.DataFrame({"date": dates, "net_return": 0.0005})
    is_df, oos_df = split_is_oos(df, is_end="2022-12-31", oos_start="2023-01-01")
    assert pd.to_datetime(is_df["date"]).max() <= pd.Timestamp("2022-12-31")
    assert pd.to_datetime(oos_df["date"]).min() >= pd.Timestamp("2023-01-01")

    with pytest.raises(LookAheadLeakageError):
        split_is_oos(df, is_end="2023-01-01", oos_start="2022-12-31")

    # Synthetic future-return leakage: signal at t equals return at t+1
    rng = np.random.default_rng(5)
    ret_panel = pd.DataFrame({"A": rng.normal(0, 0.01, size=100)}, index=dates[:100])
    leaked_sig = pd.DataFrame(
        {
            "date": dates[:80],
            "ticker": "A",
            "signal_name": "leaked",
            "signal_value": ret_panel["A"].shift(-1).iloc[:80].values,
            "available_date": dates[:80],
        }
    )
    with pytest.raises(LookAheadLeakageError):
        detect_signal_leakage(leaked_sig, ret_panel)


def test_out_of_sample_supported_requires_significant_oos_alpha():
    from erp_core.backtesting.robustness import classify_strategy

    # Full-period significant, OOS Sharpe > 0.30, but OOS BH q-value >= 0.05 -> cannot be out_of_sample_supported
    cls_no_oos = classify_strategy(
        observations=1500,
        net_cagr=0.18,
        net_sharpe=0.90,
        alpha_ann=0.06,
        bh_q_value=0.02,
        oos_sharpe=0.80,
        cost_50bps_sharpe=0.75,
        oos_alpha_ann=0.03,
        oos_bh_q_value=0.25,
    )
    assert cls_no_oos == "cost_robust"

    # Both OOS alpha > 0 and OOS BH q-value < 0.05 -> out_of_sample_supported
    cls_with_oos = classify_strategy(
        observations=1500,
        net_cagr=0.18,
        net_sharpe=0.90,
        alpha_ann=0.06,
        bh_q_value=0.02,
        oos_sharpe=0.80,
        cost_50bps_sharpe=0.75,
        oos_alpha_ann=0.08,
        oos_bh_q_value=0.01,
    )
    assert cls_with_oos == "out_of_sample_supported"
