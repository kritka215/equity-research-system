"""Comprehensive performance, risk, benchmark-relative, and HAC statistical evaluation."""

from __future__ import annotations

import math
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats


def _newey_west_tstat(series: np.ndarray, lags: int = 5) -> tuple[float, float, float]:
    """Compute Newey-West HAC t-statistic, two-sided p-value, and standard error for mean of series."""
    n = len(series)
    if n < 20:
        return np.nan, np.nan, np.nan
    mu = float(series.mean())
    e = series - mu
    gamma0 = float(np.dot(e, e) / n)
    var_nw = gamma0
    for k in range(1, min(lags, n - 1) + 1):
        w = 1.0 - k / (lags + 1.0)
        cov_k = float(np.dot(e[k:], e[:-k]) / n)
        var_nw += 2.0 * w * cov_k
    se = math.sqrt(max(var_nw / n, 1e-18))
    t_stat = mu / se
    p_val = float(2.0 * (1.0 - stats.t.cdf(abs(t_stat), df=n - 1)))
    return t_stat, p_val, se


def evaluate_strategy_performance(
    returns: pd.Series,
    benchmark_returns: pd.Series | None = None,
    rf_daily: pd.Series | None = None,
    turnover_series: pd.Series | None = None,
    periods_per_year: int = 252,
) -> dict[str, Any]:
    """Compute return, risk, drawdown, benchmark-relative, and HAC inference metrics."""
    r = pd.to_numeric(returns, errors="coerce").dropna()
    n = len(r)
    if n < 20:
        return {"observations": n, "cagr": np.nan, "sharpe": np.nan}

    wealth = (1.0 + r).cumprod()
    total_return = float(wealth.iloc[-1] - 1.0)
    years = n / float(periods_per_year)
    cagr = float(wealth.iloc[-1] ** (1.0 / years) - 1.0) if wealth.iloc[-1] > 0 and years > 0 else np.nan
    ann_arith = float(r.mean() * periods_per_year)
    ann_vol = float(r.std(ddof=1) * math.sqrt(periods_per_year))

    rf = rf_daily.reindex(r.index).fillna(0.0) if rf_daily is not None else pd.Series(0.0, index=r.index)
    excess_rf = r - rf
    sharpe = (
        float(excess_rf.mean() / excess_rf.std(ddof=1) * math.sqrt(periods_per_year))
        if excess_rf.std(ddof=1) > 0
        else np.nan
    )

    downside = excess_rf[excess_rf < 0]
    down_dev = float(np.sqrt(np.mean(downside ** 2)) * math.sqrt(periods_per_year)) if len(downside) > 0 else np.nan
    sortino = float((excess_rf.mean() * periods_per_year) / down_dev) if pd.notna(down_dev) and down_dev > 0 else np.nan

    peak = wealth.cummax()
    dd = wealth / peak - 1.0
    max_dd = float(dd.min())
    calmar = float(cagr / abs(max_dd)) if pd.notna(cagr) and max_dd < 0 else np.nan

    # Max drawdown duration in trading days
    in_dd = dd < 0
    dd_dur = int(in_dd.groupby((~in_dd).cumsum()).sum().max()) if in_dd.any() else 0

    var_95 = float(np.percentile(r, 5))
    cvar_95 = float(r[r <= var_95].mean()) if (r <= var_95).any() else var_95

    win_rate = float((r > 0).mean())
    avg_win = float(r[r > 0].mean()) if (r > 0).any() else 0.0
    avg_loss = float(r[r < 0].mean()) if (r < 0).any() else 0.0
    profit_factor = float(r[r > 0].sum() / abs(r[r < 0].sum())) if (r < 0).any() else np.nan

    # Lo (2002) asymptotic standard error for annualized Sharpe ratio
    sr_daily = float(excess_rf.mean() / excess_rf.std(ddof=1)) if excess_rf.std(ddof=1) > 0 else np.nan
    sharpe_se_ann = (
        math.sqrt((1.0 + 0.5 * (sr_daily ** 2)) / n) * math.sqrt(periods_per_year)
        if pd.notna(sr_daily)
        else np.nan
    )
    sharpe_ci95_low = float(sharpe - 1.96 * sharpe_se_ann) if pd.notna(sharpe) and pd.notna(sharpe_se_ann) else np.nan
    sharpe_ci95_high = float(sharpe + 1.96 * sharpe_se_ann) if pd.notna(sharpe) and pd.notna(sharpe_se_ann) else np.nan

    # Benchmark-relative
    beta = alpha_ann = ir = te = active_ret = alpha_tstat = alpha_pval = alpha_ci95_low = alpha_ci95_high = np.nan
    if benchmark_returns is not None:
        bm = pd.to_numeric(benchmark_returns, errors="coerce").reindex(r.index).dropna()
        common = r.index.intersection(bm.index)
        if len(common) >= 20:
            rc = r.loc[common]
            bmc = bm.loc[common]
            rfc = rf.loc[common]
            act = rc - bmc
            active_ret = float(act.mean() * periods_per_year)
            te = float(act.std(ddof=1) * math.sqrt(periods_per_year))
            ir = float(active_ret / te) if te > 0 else np.nan

            cov = float(np.cov(rc - rfc, bmc - rfc, ddof=1)[0, 1])
            var_m = float(np.var(bmc - rfc, ddof=1))
            if var_m > 0:
                beta = cov / var_m
                alpha_daily = (rc - rfc) - beta * (bmc - rfc)
                alpha_ann = float(alpha_daily.mean() * periods_per_year)
                alpha_tstat, alpha_pval, alpha_se_daily = _newey_west_tstat(alpha_daily.to_numpy())
                alpha_se_ann = alpha_se_daily * periods_per_year if pd.notna(alpha_se_daily) else np.nan
                if pd.notna(alpha_se_ann):
                    alpha_ci95_low = float(alpha_ann - 1.96 * alpha_se_ann)
                    alpha_ci95_high = float(alpha_ann + 1.96 * alpha_se_ann)

    mean_tstat, mean_pval, _ = _newey_west_tstat(excess_rf.to_numpy())
    avg_turn = float(turnover_series.sum() / max(years, 1e-6)) if turnover_series is not None else np.nan

    return {
        "observations": n,
        "total_return": total_return,
        "cagr": cagr,
        "ann_arith_return": ann_arith,
        "ann_volatility": ann_vol,
        "sharpe": sharpe,
        "sharpe_ci95_low": sharpe_ci95_low,
        "sharpe_ci95_high": sharpe_ci95_high,
        "sortino": sortino,
        "max_drawdown": max_dd,
        "max_dd_duration_days": dd_dur,
        "calmar": calmar,
        "var_95_daily": var_95,
        "cvar_95_daily": cvar_95,
        "beta": beta,
        "alpha_ann": alpha_ann,
        "alpha_ci95_low": alpha_ci95_low,
        "alpha_ci95_high": alpha_ci95_high,
        "alpha_nw_tstat": alpha_tstat,
        "alpha_nw_pvalue": alpha_pval,
        "information_ratio": ir,
        "tracking_error": te,
        "active_return": active_ret,
        "excess_rf_nw_tstat": mean_tstat,
        "excess_rf_nw_pvalue": mean_pval,
        "win_rate": win_rate,
        "avg_win": avg_win,
        "avg_loss": avg_loss,
        "profit_factor": profit_factor,
        "annualized_turnover": avg_turn,
    }
