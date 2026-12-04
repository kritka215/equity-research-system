"""
MARKET INTELLIGENCE ENGINE (company-agnostic).

Provides reusable historical performance, risk, volatility, drawdown,
rolling beta, benchmark capture, and correlation analytics.
Does not modify or duplicate erp_core.market_data; builds on top of it.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def validate_price_df(
    df: pd.DataFrame,
    ticker: str,
    as_of: str | pd.Timestamp | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Validate and clean an OHLCV DataFrame:
    - Ensure DatetimeIndex, sorted ascending, no duplicate dates (keep last).
    - Filter strictly <= as_of (removes intraday partial bars after as_of).
    - Check for missing values in Close / Adj Close and extreme daily jumps.
    """
    d = df.copy()
    d.index = pd.to_datetime(d.index)
    d = d.sort_index()
    n_dups = int(d.index.duplicated().sum())
    if n_dups > 0:
        d = d[~d.index.duplicated(keep="last")]

    if as_of is not None:
        cutoff = pd.Timestamp(as_of)
        d = d[d.index <= cutoff]

    d = d.dropna(subset=["Close", "Adj Close"])
    if d.empty:
        raise ValueError(f"{ticker}: no valid price observations remaining after validation.")

    ret = d["Adj Close"].pct_change().dropna()
    outliers_gt_25pct = int((ret.abs() > 0.25).sum())
    b_days = pd.bdate_range(d.index[0], d.index[-1])
    missing_bdays = int(len(b_days.difference(d.index)))

    meta = {
        "ticker": ticker,
        "start_date": str(d.index[0].date()),
        "end_date": str(d.index[-1].date()),
        "n_obs": int(len(d)),
        "duplicate_dates_removed": n_dups,
        "missing_weekdays_incl_holidays": missing_bdays,
        "daily_moves_gt_25pct": outliers_gt_25pct,
        "final_close": float(d["Close"].iloc[-1]),
        "final_adj_close": float(d["Adj Close"].iloc[-1]),
    }
    return d, meta


def align_price_panel(
    price_dict: dict[str, pd.DataFrame],
    col: str = "Adj Close",
    start: str | None = None,
    end: str | None = None,
) -> pd.DataFrame:
    """Align multiple tickers onto a common inner-join trading calendar."""
    series_list = {}
    for t, df in price_dict.items():
        s = df[col].dropna().copy()
        s.index = pd.to_datetime(s.index)
        if start is not None:
            s = s[s.index >= pd.Timestamp(start)]
        if end is not None:
            s = s[s.index <= pd.Timestamp(end)]
        series_list[t] = s
    panel = pd.DataFrame(series_list).dropna(how="any").sort_index()
    return panel


def compute_returns_panel(prices_panel: pd.DataFrame, freq: str = "D") -> pd.DataFrame:
    """Simple returns at D (daily), W (W-FRI), M (ME), or Y (YE)."""
    p = prices_panel.sort_index()
    if freq == "D":
        return p.pct_change().dropna(how="all")
    rule = {"W": "W-FRI", "M": "ME", "Y": "YE"}[freq]
    return p.resample(rule).last().pct_change().dropna(how="all")


def check_dividend_yield_consistency(adj_close: pd.Series, close: pd.Series) -> dict:
    """
    Verify that total return (Adj Close) minus price return (Close) is
    consistent with cumulative / annualized dividend yield.
    """
    df = pd.concat([adj_close, close], axis=1, join="inner").dropna()
    df.columns = ["adj", "close"]
    years = (df.index[-1] - df.index[0]).days / 365.25
    tot_cum = float(df["adj"].iloc[-1] / df["adj"].iloc[0] - 1.0)
    prc_cum = float(df["close"].iloc[-1] / df["close"].iloc[0] - 1.0)
    tot_ann = float((1.0 + tot_cum) ** (1.0 / years) - 1.0) if years > 0 else np.nan
    prc_ann = float((1.0 + prc_cum) ** (1.0 / years) - 1.0) if years > 0 else np.nan
    return {
        "years": round(years, 2),
        "total_return_cum": tot_cum,
        "price_return_cum": prc_cum,
        "total_return_ann": tot_ann,
        "price_return_ann": prc_ann,
        "implied_div_yield_ann": tot_ann - prc_ann,
    }


def rolling_returns(ret: pd.Series, window_days: int = 252) -> pd.Series:
    """Rolling annualized compound return over `window_days` trading days."""
    r = ret.dropna()
    if len(r) < window_days:
        return pd.Series(dtype=float, index=r.index)
    log_r = np.log1p(r)
    roll_sum = log_r.rolling(window_days).sum()
    return np.expm1(roll_sum * (252.0 / window_days)).dropna()


def calendar_year_returns(prices: pd.Series) -> pd.Series:
    """Calendar-year total returns using year-end prices (first obs as base for year 1)."""
    p = prices.dropna().sort_index()
    ann = p.resample("YE").last()
    # Prepend the very first observation so the initial year has a return
    first_val = pd.Series([p.iloc[0]], index=[p.index[0]])
    rets = ann.pct_change()
    rets.iloc[0] = ann.iloc[0] / first_val.iloc[0] - 1.0
    rets.index = rets.index.year
    rets.index.name = "calendar_year"
    return rets


def downside_deviation(
    ret: pd.Series,
    mar: pd.Series | float = 0.0,
    periods_per_year: int = 252,
) -> float:
    """
    Annualized downside deviation relative to MAR (e.g. daily risk-free rate),
    computed over ALL observations: sqrt(mean(min(0, r - mar)^2)) * sqrt(periods_per_year).
    """
    r = ret.dropna()
    if isinstance(mar, pd.Series):
        aligned = pd.concat([r, mar], axis=1, join="inner").dropna()
        diff = aligned.iloc[:, 0] - aligned.iloc[:, 1]
    else:
        diff = r - float(mar)
    downside = np.minimum(0.0, diff.to_numpy(dtype=float))
    return float(np.sqrt(np.mean(downside ** 2)) * np.sqrt(periods_per_year))


def risk_metrics(
    ret: pd.Series,
    rf_series: pd.Series | float = 0.0,
    beta: float | None = None,
    periods_per_year: int = 252,
) -> dict:
    """
    Comprehensive risk and risk-adjusted return metrics.
    Supports both constant scalar rf and time-varying per-period rf_series.

    Return & annualization conventions:
    - `ann_return`: Geometric (compound) annualized return using trading-day scaling
      `(1 + R_cum) ** (periods_per_year / n_obs) - 1`. (Note: `check_dividend_yield_consistency`
      uses calendar-day `365.25` scaling so dividend yield is directly comparable to annual yields.)
    - `sharpe` & `sortino`: Use *arithmetic* annualized excess return `mean(r - rf) * periods_per_year`
      divided by annualized excess std or annualized downside deviation (`MAR = rf`).
    - `treynor`: Uses *geometric* compound excess return `(ann_return - mean_ann_rf) / beta`.
      Because high-volatility assets suffer variance drag (~0.5 * sigma^2), arithmetic excess
      return can be slightly positive while geometric excess return is negative, producing
      opposite signs between Sharpe/Sortino and Treynor near zero return.
    """
    r = ret.dropna()
    n = len(r)
    if n < 2:
        raise ValueError("Need at least 2 observations for risk_metrics.")

    wealth = (1.0 + r).cumprod()
    ann_ret = float(wealth.iloc[-1] ** (periods_per_year / n) - 1.0)
    ann_vol = float(r.std(ddof=1) * np.sqrt(periods_per_year))
    dd_series = wealth / wealth.cummax() - 1.0
    max_dd = float(dd_series.min())

    if isinstance(rf_series, pd.Series):
        aligned = pd.concat([r, rf_series], axis=1, join="inner").dropna()
        r_al = aligned.iloc[:, 0]
        rf_al = aligned.iloc[:, 1]
        ex = r_al - rf_al
        mean_ann_rf = float((1.0 + rf_al.mean()) ** periods_per_year - 1.0)
        dd_dev = downside_deviation(r_al, mar=rf_al, periods_per_year=periods_per_year)
        ex_std = float(ex.std(ddof=1))
        sharpe = float(ex.mean() / ex_std * np.sqrt(periods_per_year)) if ex_std > 0 else np.nan
        # Sortino uses annualized excess return over downside deviation
        ann_ex_ret = float(ex.mean() * periods_per_year)
        sortino = float(ann_ex_ret / dd_dev) if dd_dev > 0 else np.nan
    else:
        rf_per_period = (1.0 + float(rf_series)) ** (1.0 / periods_per_year) - 1.0
        ex = r - rf_per_period
        mean_ann_rf = float(rf_series)
        dd_dev = downside_deviation(r, mar=rf_per_period, periods_per_year=periods_per_year)
        ex_std = float(ex.std(ddof=1))
        sharpe = float(ex.mean() / ex_std * np.sqrt(periods_per_year)) if ex_std > 0 else np.nan
        ann_ex_ret = float(ex.mean() * periods_per_year)
        sortino = float(ann_ex_ret / dd_dev) if dd_dev > 0 else np.nan

    treynor = float((ann_ret - mean_ann_rf) / beta) if (beta is not None and beta != 0) else np.nan
    calmar = float(ann_ret / abs(max_dd)) if max_dd < 0 else np.nan

    return {
        "n_obs": int(n),
        "ann_return": ann_ret,
        "ann_vol": ann_vol,
        "downside_deviation": dd_dev,
        "sharpe": sharpe,
        "sortino": sortino,
        "treynor": treynor,
        "max_drawdown": max_dd,
        "calmar": calmar,
        "mean_ann_rf": mean_ann_rf,
    }


def drawdown_table(
    series: pd.Series,
    is_return: bool = False,
    top_n: int = 5,
) -> pd.DataFrame:
    """
    Identify distinct peak-to-trough-to-recovery drawdown episodes.
    If an episode has not recovered by the end of the sample, recovery_date is NaT.
    """
    s = series.dropna().sort_index()
    wealth = (1.0 + s).cumprod() if is_return else s
    cum_max = wealth.cummax()
    dd = wealth / cum_max - 1.0

    episodes = []
    in_dd = False
    peak_date = wealth.index[0]
    peak_val = float(wealth.iloc[0])
    trough_date = peak_date
    trough_val = peak_val
    trough_dd = 0.0

    for dt_idx, val in wealth.items():
        val = float(val)
        cur_dd = float(dd.loc[dt_idx])
        if not in_dd:
            if cur_dd < 0:
                in_dd = True
                trough_date = dt_idx
                trough_val = val
                trough_dd = cur_dd
            else:
                peak_date = dt_idx
                peak_val = val
        else:
            if cur_dd < trough_dd:
                trough_dd = cur_dd
                trough_date = dt_idx
                trough_val = val
            if val >= peak_val:
                episodes.append({
                    "peak_date": peak_date,
                    "trough_date": trough_date,
                    "recovery_date": dt_idx,
                    "peak_value": peak_val,
                    "trough_value": trough_val,
                    "depth": trough_dd,
                    "days_to_trough": int((trough_date - peak_date).days),
                    "days_to_recovery": int((dt_idx - trough_date).days),
                    "total_duration_days": int((dt_idx - peak_date).days),
                    "recovered": True,
                })
                in_dd = False
                peak_date = dt_idx
                peak_val = val

    if in_dd:
        end_dt = wealth.index[-1]
        episodes.append({
            "peak_date": peak_date,
            "trough_date": trough_date,
            "recovery_date": pd.NaT,
            "peak_value": peak_val,
            "trough_value": trough_val,
            "depth": trough_dd,
            "days_to_trough": int((trough_date - peak_date).days),
            "days_to_recovery": np.nan,
            "total_duration_days": int((end_dt - peak_date).days),
            "recovered": False,
        })

    if not episodes:
        return pd.DataFrame(columns=[
            "rank", "peak_date", "trough_date", "recovery_date", "depth",
            "days_to_trough", "days_to_recovery", "total_duration_days", "recovered"
        ])

    df = pd.DataFrame(episodes).sort_values("depth", ascending=True).head(top_n).reset_index(drop=True)
    df.insert(0, "rank", range(1, len(df) + 1))
    return df


def rolling_beta(
    stock_ret: pd.Series,
    market_ret: pd.Series,
    window: int = 52,
) -> pd.DataFrame:
    """
    Rolling OLS beta with standard error, 95% confidence interval, alpha, and R^2.
    """
    df = pd.concat([stock_ret, market_ret], axis=1, join="inner").dropna()
    df.columns = ["s", "m"]
    rows = []
    s_arr = df["s"].to_numpy(dtype=float)
    m_arr = df["m"].to_numpy(dtype=float)
    idx = df.index

    for i in range(window, len(df) + 1):
        y = s_arr[i - window : i]
        x = m_arr[i - window : i]
        X = np.column_stack([np.ones(window), x])
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        resid = y - X @ coef
        s2 = float((resid @ resid) / (window - 2))
        var_x = float(((x - x.mean()) ** 2).sum())
        se_beta = float(np.sqrt(s2 / var_x)) if var_x > 0 else np.nan
        tss = float(((y - y.mean()) ** 2).sum())
        r2 = float(1.0 - (resid @ resid) / tss) if tss > 0 else np.nan
        beta = float(coef[1])
        rows.append({
            "date": idx[i - 1],
            "beta_raw": beta,
            "beta_blume": 0.67 * beta + 0.33,
            "alpha": float(coef[0]),
            "se_beta": se_beta,
            "ci95_low": beta - 1.96 * se_beta,
            "ci95_high": beta + 1.96 * se_beta,
            "r_squared": r2,
        })
    return pd.DataFrame(rows).set_index("date")


def benchmark_comparison_metrics(
    stock_ret: pd.Series,
    bench_ret: pd.Series,
    periods_per_year: int = 252,
) -> dict:
    """
    Active return, tracking error, information ratio, up/down market capture,
    up/down beta, and high-volatility regime relative performance.
    """
    df = pd.concat([stock_ret, bench_ret], axis=1, join="inner").dropna()
    df.columns = ["s", "b"]
    n = len(df)
    s, b = df["s"], df["b"]

    s_ann = float((1.0 + s).prod() ** (periods_per_year / n) - 1.0)
    b_ann = float((1.0 + b).prod() ** (periods_per_year / n) - 1.0)
    active_ann = s_ann - b_ann
    te = float((s - b).std(ddof=1) * np.sqrt(periods_per_year))
    ir = float(active_ann / te) if te > 0 else np.nan

    up = df[df["b"] > 0]
    dn = df[df["b"] < 0]
    up_cap = float(up["s"].mean() / up["b"].mean()) if len(up) > 0 and up["b"].mean() != 0 else np.nan
    dn_cap = float(dn["s"].mean() / dn["b"].mean()) if len(dn) > 0 and dn["b"].mean() != 0 else np.nan

    def _slope(sub: pd.DataFrame) -> float:
        if len(sub) < 10:
            return np.nan
        cov = np.cov(sub["s"], sub["b"], ddof=1)
        return float(cov[0, 1] / cov[1, 1]) if cov[1, 1] > 0 else np.nan

    up_beta = _slope(up)
    dn_beta = _slope(dn)

    # High-volatility regime: top quartile of 21-period rolling benchmark volatility
    roll_vol = b.rolling(21).std(ddof=1)
    q75 = roll_vol.quantile(0.75)
    high_vol = df[roll_vol >= q75]
    hv_s_ann = float((1.0 + high_vol["s"]).prod() ** (periods_per_year / len(high_vol)) - 1.0) if len(high_vol) > 0 else np.nan
    hv_b_ann = float((1.0 + high_vol["b"]).prod() ** (periods_per_year / len(high_vol)) - 1.0) if len(high_vol) > 0 else np.nan

    return {
        "n_obs": int(n),
        "stock_ann_return": s_ann,
        "bench_ann_return": b_ann,
        "active_return_ann": active_ann,
        "tracking_error_ann": te,
        "information_ratio": ir,
        "upside_capture": up_cap,
        "downside_capture": dn_cap,
        "up_market_beta": up_beta,
        "down_market_beta": dn_beta,
        "high_vol_stock_ann": hv_s_ann,
        "high_vol_bench_ann": hv_b_ann,
        "high_vol_active_ann": hv_s_ann - hv_b_ann if np.isfinite(hv_s_ann) else np.nan,
    }
