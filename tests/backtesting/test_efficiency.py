"""Tests for Phase 9 weak-form market efficiency engine."""

import numpy as np
import pandas as pd

from erp_core.backtesting.efficiency import (
    autocorrelation_test,
    lo_mackinlay_variance_ratio,
    run_efficiency_suite,
    runs_test,
)


def test_efficiency_detects_injected_ar1_and_passes_white_noise():
    rng = np.random.default_rng(7)
    idx = pd.bdate_range("2020-01-01", periods=500)

    # Pure white noise
    wn = pd.Series(rng.normal(0.0, 0.01, size=500), index=idx)
    # Injected positive AR(1) momentum (phi = 0.35)
    ar = np.zeros(500)
    eps = rng.normal(0.0, 0.01, size=500)
    for t in range(1, 500):
        ar[t] = 0.35 * ar[t - 1] + eps[t]
    ar_s = pd.Series(ar, index=idx)

    ac_wn = autocorrelation_test(wn, lag=1)
    ac_ar = autocorrelation_test(ar_s, lag=1)
    assert ac_ar["coef"] > 0.20
    assert ac_ar["p_value"] < 0.001
    assert ac_wn["p_value"] > 0.05

    vr_ar = lo_mackinlay_variance_ratio(ar_s, q=5)
    assert vr_ar["vr"] > 1.2
    assert vr_ar["p_value"] < 0.01

    rt_ar = runs_test(ar_s)
    assert rt_ar["observed_runs"] < rt_ar["expected_runs"]

    panel = pd.DataFrame({"WN": wn, "AR1": ar_s}, index=idx)
    suite = run_efficiency_suite(panel, lags=[1], vr_periods=[5], freq_label="D")
    assert "adjusted_p_value" in suite.columns
    ar_row = suite[(suite["ticker"] == "AR1") & (suite["test"] == "return_autocorr_lag_1")].iloc[0]
    assert ar_row["interpretation"] == "statistically_significant_dependence"
