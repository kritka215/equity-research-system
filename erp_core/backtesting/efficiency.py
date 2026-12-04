"""Weak-form market efficiency statistical tests for Phase 9."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from erp_core.macro import benjamini_hochberg


def _clean_series(s: pd.Series) -> pd.Series:
    return pd.to_numeric(s, errors="coerce").dropna()


def autocorrelation_test(series: pd.Series, lag: int = 1) -> dict[str, Any]:
    """Compute sample autocorrelation at `lag` with Ljung-Box Q statistic and p-value."""
    s = _clean_series(series)
    n = len(s)
    if n <= lag + 5:
        return {"n": n, "coef": np.nan, "se": np.nan, "stat": np.nan, "p_value": np.nan}

    x = s.to_numpy(dtype=float)
    xc = x - x.mean()
    denom = float(np.dot(xc, xc))
    if denom <= 0:
        return {"n": n, "coef": np.nan, "se": np.nan, "stat": np.nan, "p_value": np.nan}

    # Cumulative Ljung-Box Q up to `lag`
    q_sum = 0.0
    rho_lag = 0.0
    for k in range(1, lag + 1):
        rk = float(np.dot(xc[k:], xc[:-k]) / denom)
        if k == lag:
            rho_lag = rk
        q_sum += (rk ** 2) / (n - k)
    q_stat = n * (n + 2) * q_sum
    p_val = float(1.0 - stats.chi2.cdf(q_stat, df=lag))
    se = 1.0 / math.sqrt(n)
    return {"n": n, "coef": rho_lag, "se": se, "stat": q_stat, "p_value": p_val}


def lo_mackinlay_variance_ratio(series: pd.Series, q: int = 5) -> dict[str, Any]:
    """Heteroskedasticity-robust Lo-MacKinlay Variance Ratio test for holding period q."""
    s = _clean_series(series)
    n = len(s)
    if n < max(q * 4, 30):
        return {"n": n, "vr": np.nan, "stat": np.nan, "p_value": np.nan}

    r = s.to_numpy(dtype=float)
    mu = float(r.mean())
    r_dm = r - mu
    var_1 = float(np.sum(r_dm ** 2) / (n - 1))
    if var_1 <= 0:
        return {"n": n, "vr": np.nan, "stat": np.nan, "p_value": np.nan}

    # Overlapping q-period demeaned returns
    cs = np.concatenate(([0.0], np.cumsum(r_dm)))
    r_q = cs[q:] - cs[:-q]
    m = q * (n - q + 1) * (1.0 - q / n)
    var_q = float(np.sum(r_q ** 2) / m)
    vr = var_q / var_1

    # Heteroskedasticity-robust asymptotic variance theta(q)
    denom_sq = float(np.sum(r_dm ** 2)) ** 2
    theta = 0.0
    for k in range(1, q):
        delta_k = n * float(np.sum((r_dm[k:] ** 2) * (r_dm[:-k] ** 2))) / denom_sq
        theta += ((2.0 * (q - k) / q) ** 2) * delta_k

    if theta <= 0:
        return {"n": n, "vr": vr, "stat": np.nan, "p_value": np.nan}
    z_star = math.sqrt(n) * (vr - 1.0) / math.sqrt(theta)
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z_star))))
    return {"n": n, "vr": vr, "stat": z_star, "p_value": p_val}


def runs_test(series: pd.Series) -> dict[str, Any]:
    """Wald-Wolfowitz runs test on signs of non-zero returns."""
    s = _clean_series(series)
    signs = np.sign(s[s != 0].to_numpy(dtype=float))
    n = len(signs)
    n_pos = int((signs > 0).sum())
    n_neg = int((signs < 0).sum())
    if n < 20 or n_pos == 0 or n_neg == 0:
        return {
            "n": n,
            "n_pos": n_pos,
            "n_neg": n_neg,
            "observed_runs": 0,
            "expected_runs": np.nan,
            "stat": np.nan,
            "p_value": np.nan,
        }

    obs_runs = int(1 + np.sum(signs[1:] != signs[:-1]))
    exp_runs = 1.0 + (2.0 * n_pos * n_neg) / n
    var_runs = (2.0 * n_pos * n_neg * (2.0 * n_pos * n_neg - n)) / ((n ** 2) * (n - 1))
    if var_runs <= 0:
        return {
            "n": n,
            "n_pos": n_pos,
            "n_neg": n_neg,
            "observed_runs": obs_runs,
            "expected_runs": exp_runs,
            "stat": np.nan,
            "p_value": np.nan,
        }
    z = (obs_runs - exp_runs) / math.sqrt(var_runs)
    p_val = float(2.0 * (1.0 - stats.norm.cdf(abs(z))))
    return {
        "n": n,
        "n_pos": n_pos,
        "n_neg": n_neg,
        "observed_runs": obs_runs,
        "expected_runs": exp_runs,
        "stat": z,
        "p_value": p_val,
    }


def calendar_anomaly_tests(series: pd.Series) -> list[dict[str, Any]]:
    """Test Day-of-Week, Turn-of-Month, and January effects on daily returns."""
    s = _clean_series(series)
    if not isinstance(s.index, pd.DatetimeIndex) or len(s) < 120:
        return []

    out: list[dict[str, Any]] = []
    # 1. Day-of-week ANOVA
    groups = [s[s.index.day_of_week == d].to_numpy() for d in range(5)]
    if all(len(g) >= 20 for g in groups):
        f_stat, p_val = stats.f_oneway(*groups)
        out.append({"test": "calendar_day_of_week_anova", "n": len(s), "stat": float(f_stat), "p_value": float(p_val)})

    # 2. Turn-of-month (last trading day or first 3 calendar days of month)
    is_tom = (s.index.day <= 3) | (s.index.is_month_end)
    g_tom = s[is_tom].to_numpy()
    g_other = s[~is_tom].to_numpy()
    if len(g_tom) >= 20 and len(g_other) >= 50:
        t_stat, p_val = stats.ttest_ind(g_tom, g_other, equal_var=False)
        out.append({"test": "calendar_turn_of_month", "n": len(s), "stat": float(t_stat), "p_value": float(p_val)})

    # 3. January effect
    g_jan = s[s.index.month == 1].to_numpy()
    g_rest = s[s.index.month != 1].to_numpy()
    if len(g_jan) >= 20 and len(g_rest) >= 50:
        t_stat, p_val = stats.ttest_ind(g_jan, g_rest, equal_var=False)
        out.append({"test": "calendar_january_effect", "n": len(s), "stat": float(t_stat), "p_value": float(p_val)})

    return out


def run_efficiency_suite(
    return_panel: pd.DataFrame,
    lags: list[int] | None = None,
    vr_periods: list[int] | None = None,
    freq_label: str = "D",
    fdr_alpha: float = 0.05,
) -> pd.DataFrame:
    """Run all weak-form efficiency and volatility-clustering tests with BH-FDR adjustment."""
    lags = lags or [1, 2, 5, 10]
    vr_periods = vr_periods or [2, 5, 10, 20]
    rows: list[dict[str, Any]] = []

    for ticker in return_panel.columns:
        s = _clean_series(return_panel[ticker])
        if len(s) < 30:
            rows.append(
                {
                    "ticker": ticker,
                    "test": "sample_sufficiency",
                    "frequency": freq_label,
                    "sample_start": None,
                    "sample_end": None,
                    "sample_size": len(s),
                    "estimate": np.nan,
                    "statistic": np.nan,
                    "p_value": np.nan,
                    "interpretation": "insufficient_sample",
                    "limitation": "Fewer than 30 valid observations",
                }
            )
            continue

        d_start = str(s.index.min().date())
        d_end = str(s.index.max().date())

        for lag in lags:
            ac = autocorrelation_test(s, lag=lag)
            rows.append(
                {
                    "ticker": ticker,
                    "test": f"return_autocorr_lag_{lag}",
                    "frequency": freq_label,
                    "sample_start": d_start,
                    "sample_end": d_end,
                    "sample_size": ac["n"],
                    "estimate": ac["coef"],
                    "statistic": ac["stat"],
                    "p_value": ac["p_value"],
                    "limitation": "Linear serial dependence only; sensitive to outliers",
                }
            )
            vc = autocorrelation_test(s ** 2, lag=lag)
            rows.append(
                {
                    "ticker": ticker,
                    "test": f"volatility_clustering_sq_lag_{lag}",
                    "frequency": freq_label,
                    "sample_start": d_start,
                    "sample_end": d_end,
                    "sample_size": vc["n"],
                    "estimate": vc["coef"],
                    "statistic": vc["stat"],
                    "p_value": vc["p_value"],
                    "limitation": "Volatility clustering does not imply return predictability",
                }
            )

        for q in vr_periods:
            vr = lo_mackinlay_variance_ratio(s, q=q)
            rows.append(
                {
                    "ticker": ticker,
                    "test": f"variance_ratio_q_{q}",
                    "frequency": freq_label,
                    "sample_start": d_start,
                    "sample_end": d_end,
                    "sample_size": vr["n"],
                    "estimate": vr["vr"],
                    "statistic": vr["stat"],
                    "p_value": vr["p_value"],
                    "limitation": "Tests random walk increments; non-significance does not prove efficiency",
                }
            )

        rt = runs_test(s)
        rows.append(
            {
                "ticker": ticker,
                "test": "runs_test_sign",
                "frequency": freq_label,
                "sample_start": d_start,
                "sample_end": d_end,
                "sample_size": rt["n"],
                "estimate": rt["observed_runs"] - rt["expected_runs"] if pd.notna(rt["expected_runs"]) else np.nan,
                "statistic": rt["stat"],
                "p_value": rt["p_value"],
                "limitation": "Ignores return magnitude",
            }
        )

        if freq_label == "D":
            for cal in calendar_anomaly_tests(s):
                rows.append(
                    {
                        "ticker": ticker,
                        "test": cal["test"],
                        "frequency": freq_label,
                        "sample_start": d_start,
                        "sample_end": d_end,
                        "sample_size": cal["n"],
                        "estimate": np.nan,
                        "statistic": cal["stat"],
                        "p_value": cal["p_value"],
                        "limitation": "Calendar subsamples; economic significance requires cost-adjusted test",
                    }
                )

    df = pd.DataFrame(rows)
    if df.empty:
        return df

    valid_mask = df["p_value"].notna()
    df["adjusted_p_value"] = np.nan
    if valid_mask.any():
        df.loc[valid_mask, "adjusted_p_value"] = benjamini_hochberg(df.loc[valid_mask, "p_value"].to_numpy())

    def _interp(row: pd.Series) -> str:
        if pd.isna(row["adjusted_p_value"]):
            return "insufficient_sample"
        if row["adjusted_p_value"] < fdr_alpha:
            if str(row["test"]).startswith("volatility_clustering"):
                return "significant_volatility_clustering"
            return "statistically_significant_dependence"
        return "no_statistically_significant_evidence"

    df["interpretation"] = df.apply(_interp, axis=1)
    return df
