"""Tests for Phase 9 performance and HAC statistical evaluation."""

import numpy as np
import pandas as pd
import pytest

from erp_core.backtesting.evaluation import evaluate_strategy_performance


def test_evaluation_cagr_sharpe_drawdown_and_benchmark():
    dates = pd.bdate_range("2020-01-01", periods=252)
    r = pd.Series(np.full(252, 0.0004), index=dates)
    r.iloc[10:20] = -0.01
    bm = pd.Series(np.full(252, 0.0002), index=dates)
    rf = pd.Series(np.zeros(252), index=dates)
    ev = evaluate_strategy_performance(r, bm, rf)
    assert ev["observations"] == 252
    assert ev["max_drawdown"] < 0
    assert ev["sharpe"] is not None
    assert ev["information_ratio"] is not None
