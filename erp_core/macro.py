"""
MACROECONOMIC INTELLIGENCE ENGINE (company-agnostic).

Provides:
- Cached FRED CSV ingestion with retry/backoff and graceful gap handling.
- Time-varying daily risk-free rate conversion from DTB3.
- Daily-to-monthly frequency alignment and stationary transformations (changes/returns).
- Pre-specified lag {0, 1, 3} month correlation and sensitivity analysis.
"""
from __future__ import annotations

import datetime as dt
import io
import json
import time
from pathlib import Path
import numpy as np
import pandas as pd
import requests
from scipy import stats


def fetch_fred_series(
    series_id: str,
    cache_dir: str | Path = "data/raw/macro",
    max_age_days: int = 3,
    timeout: int = 15,
    max_retries: int = 3,
    force: bool = False,
) -> tuple[pd.Series | None, dict]:
    """
    Fetch a FRED series via public CSV endpoint with local caching and exponential backoff.
    Note: FRED returns current-vintage (revised) series, not real-time ALFRED vintages.
    """
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    files = sorted(cache.glob(f"{series_id}_*.csv"))
    latest = files[-1] if files else None

    if latest is not None and not force:
        try:
            stamp = dt.datetime.strptime(latest.stem.split("_")[-1], "%Y%m%d")
            if (dt.datetime.now() - stamp).days <= max_age_days:
                df = pd.read_csv(latest, index_col=0, parse_dates=True)
                s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
                s.name = series_id
                return s, {
                    "series_id": series_id,
                    "status": "cached",
                    "retrieved_at": stamp.isoformat(),
                    "start_date": str(s.index[0].date()) if not s.empty else None,
                    "end_date": str(s.index[-1].date()) if not s.empty else None,
                    "n_obs": int(len(s)),
                    "source": f"https://fred.stlouisfed.org/series/{series_id}",
                }
        except Exception:
            pass

    url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
    last_err = None
    for attempt in range(max_retries):
        try:
            resp = requests.get(url, timeout=timeout)
            resp.raise_for_status()
            df = pd.read_csv(io.StringIO(resp.text), index_col=0, parse_dates=True)
            s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
            if s.empty:
                raise ValueError(f"Empty series returned for {series_id}")
            s.name = series_id
            out_csv = cache / f"{series_id}_{dt.date.today():%Y%m%d}.csv"
            s.to_frame(name=series_id).to_csv(out_csv)
            meta = {
                "series_id": series_id,
                "status": "downloaded",
                "retrieved_at": dt.datetime.now().isoformat(),
                "start_date": str(s.index[0].date()),
                "end_date": str(s.index[-1].date()),
                "n_obs": int(len(s)),
                "source": f"https://fred.stlouisfed.org/series/{series_id}",
            }
            (cache / f"{series_id}_{dt.date.today():%Y%m%d}.meta.json").write_text(
                json.dumps(meta, indent=2), encoding="utf-8"
            )
            return s, meta
        except Exception as e:
            last_err = str(e)
            time.sleep(1.5 * (2 ** attempt))

    # Fallback to stale cache if network failed
    if latest is not None:
        df = pd.read_csv(latest, index_col=0, parse_dates=True)
        s = pd.to_numeric(df.iloc[:, 0], errors="coerce").dropna()
        s.name = series_id
        return s, {
            "series_id": series_id,
            "status": f"stale_cache_fallback ({last_err})",
            "retrieved_at": dt.datetime.now().isoformat(),
            "start_date": str(s.index[0].date()) if not s.empty else None,
            "end_date": str(s.index[-1].date()) if not s.empty else None,
            "n_obs": int(len(s)),
            "source": f"https://fred.stlouisfed.org/series/{series_id}",
        }

    return None, {
        "series_id": series_id,
        "status": f"failed ({last_err})",
        "retrieved_at": dt.datetime.now().isoformat(),
        "start_date": None,
        "end_date": None,
        "n_obs": 0,
        "source": f"https://fred.stlouisfed.org/series/{series_id}",
    }


def build_daily_rf_series(
    dtb3: pd.Series,
    trading_dates: pd.DatetimeIndex,
    periods_per_year: int = 252,
) -> pd.Series:
    """
    Convert annualized 3M T-bill rate (DTB3, in percent e.g. 4.50) to daily
    compounded return aligned onto `trading_dates` via forward-fill.
    """
    s = dtb3.dropna().sort_index() / 100.0
    td = pd.DatetimeIndex(trading_dates).sort_values()
    combined_idx = s.index.union(td)
    aligned = s.reindex(combined_idx).ffill().bfill().reindex(td)
    daily_rf = (1.0 + aligned) ** (1.0 / periods_per_year) - 1.0
    daily_rf.name = "rf_daily"
    return daily_rf


def align_and_transform_macro(
    series: pd.Series,
    transform: str = "diff",
    pub_lag_months: int = 0,
) -> pd.Series:
    """
    Resample a macro series (daily or monthly) to month-end ('ME'),
    compute stationary change ('diff' or 'pct_change'), and optionally
    shift forward by `pub_lag_months` for predictive (publication-safe) framing.
    """
    s = series.dropna().sort_index()
    s.index = pd.to_datetime(s.index)
    monthly = s.resample("ME").last().dropna()

    if transform == "pct_change":
        out = monthly.pct_change()
    elif transform == "diff":
        out = monthly.diff()
    elif transform == "yoy_pct":
        out = monthly.pct_change(12)
    else:
        raise ValueError(f"Unknown transform: {transform}")

    if pub_lag_months > 0:
        out = out.shift(pub_lag_months)
    out.name = series.name
    return out.dropna()


def benjamini_hochberg(p_values: pd.Series | np.ndarray | list[float]) -> np.ndarray:
    """
    Compute Benjamini-Hochberg False Discovery Rate (FDR) adjusted q-values
    across a full family of m hypotheses, preserving NaN positions.
    """
    p = np.asarray(p_values, dtype=float)
    q = np.full_like(p, np.nan, dtype=float)
    valid_idx = np.where(np.isfinite(p))[0]
    m = len(valid_idx)
    if m == 0:
        return q
    p_valid = p[valid_idx]
    order = np.argsort(p_valid)
    q_valid = np.empty(m, dtype=float)
    prev = 1.0
    for rank_idx in range(m - 1, -1, -1):
        i = order[rank_idx]
        rank = rank_idx + 1
        val = min(prev, p_valid[i] * m / rank)
        q_valid[i] = val
        prev = val
    q[valid_idx] = q_valid
    return q


def macro_sensitivity_table(
    stock_monthly_ret: pd.Series,
    macro_changes: dict[str, pd.Series],
    lags: tuple[int, ...] = (0, 1, 3),
    as_of: str | pd.Timestamp | None = None,
    fdr_alpha: float = 0.05,
) -> pd.DataFrame:
    """
    Compute contemporaneous (lag=0) and pre-specified lagged (lag=1, 3 months)
    correlations and OLS sensitivities between stock monthly returns and macro changes.
    Applies Benjamini-Hochberg FDR correction across the full pre-specified hypothesis
    family (all indicators x all lags), preserving raw p-values.
    Lag k means stock_ret[t] vs macro_change[t - k].
    """
    r = stock_monthly_ret.dropna().sort_index()
    r.index = pd.to_datetime(r.index).to_period("M").to_timestamp("M")
    if as_of is not None:
        r = r[r.index <= pd.Timestamp(as_of)]

    rows = []
    for name, m_ser in macro_changes.items():
        if m_ser is None or m_ser.empty:
            continue
        m = m_ser.dropna().sort_index()
        m.index = pd.to_datetime(m.index).to_period("M").to_timestamp("M")
        for lag in lags:
            m_shifted = m.shift(lag)
            df = pd.concat([r, m_shifted], axis=1, join="inner").dropna()
            df.columns = ["ret", "macro"]
            n = len(df)
            if n < 12:
                rows.append({
                    "indicator": name, "lag_months": lag, "n_obs": n,
                    "pearson_r": np.nan, "p_value": np.nan, "ols_slope": np.nan,
                })
                continue
            corr, p_val = stats.pearsonr(df["macro"], df["ret"])
            var_m = float(df["macro"].var(ddof=1))
            cov_rm = float(df["ret"].cov(df["macro"]))
            slope = cov_rm / var_m if var_m > 0 else np.nan
            rows.append({
                "indicator": name,
                "lag_months": lag,
                "n_obs": int(n),
                "pearson_r": float(corr),
                "p_value": float(p_val),
                "ols_slope": float(slope),
            })
    out = pd.DataFrame(rows)
    if not out.empty:
        out["bh_q_value"] = benjamini_hochberg(out["p_value"])
        out["fdr_sig_5pct"] = out["bh_q_value"] <= fdr_alpha
    return out
