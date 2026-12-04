"""
MARKET DATA MODULE: prices, returns, beta, risk-free rate, market snapshot, performance statistics.

Design rules
* Raw pulls are cached with a dated filename and never edited (reproducibility). Model code reads the cache.
* yfinance is an UNOFFICIAL source: fine for the MVP, flag it in your documentation.
* Nothing here is point-in-time safe for backtests unless you slice by date yourself.
"""
from __future__ import annotations
import datetime as dt
import io
import json
from pathlib import Path
import numpy as np
import pandas as pd

DEFAULT_ERP = 0.045  # PLACEHOLDER. Replace with Damodaran's current implied ERP and record the date used.


# ----------------------------------------------------------------- prices (cached)
def _latest_cache(cache_dir: Path, stem: str):
    files = sorted(cache_dir.glob(f"{stem}_*.csv"))
    return files[-1] if files else None


def get_prices(ticker: str, start: str = "2014-01-01", end: str | None = None,
               cache_dir: str | Path = "data/raw/prices", max_age_days: int = 1,
               force: bool = False) -> pd.DataFrame:
    """Daily OHLCV with both 'Close' (split-adjusted) and 'Adj Close' (split+dividend adjusted)."""
    cache = Path(cache_dir)
    cache.mkdir(parents=True, exist_ok=True)
    stem = ticker.replace("^", "_").replace("/", "_")
    latest = _latest_cache(cache, stem)
    if latest is not None and not force:
        stamp = dt.datetime.strptime(latest.stem.split("_")[-1], "%Y%m%d")
        if (dt.datetime.now() - stamp).days <= max_age_days:
            return pd.read_csv(latest, index_col=0, parse_dates=True)
    import yfinance as yf  # lazy import so the rest of the package works offline
    df = yf.download(ticker, start=start, end=end, auto_adjust=False, progress=False)
    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)
    if df.empty:
        raise RuntimeError(f"No price data returned for {ticker}")
    out = cache / f"{stem}_{dt.date.today():%Y%m%d}.csv"
    df.to_csv(out)
    (cache / f"{stem}_{dt.date.today():%Y%m%d}.meta.json").write_text(
        json.dumps({"ticker": ticker, "retrieved_at": dt.datetime.now().isoformat(),
                    "source": "yfinance", "start": start, "end": end}))
    return df


def to_returns(prices: pd.DataFrame, col: str = "Adj Close", freq: str = "W") -> pd.Series:
    """Simple returns at D (daily), W (weekly, Friday close) or M (month-end)."""
    s = prices[col].dropna()
    if freq != "D":
        s = s.resample({"W": "W-FRI", "M": "ME"}[freq]).last()
    return s.pct_change().dropna()


# ----------------------------------------------------------------- beta
def estimate_beta(stock_ret: pd.Series, market_ret: pd.Series, years: int = 5,
                  freq_per_year: int = 52) -> dict:
    """
    OLS of stock on market returns: r_s = alpha + beta * r_m + e.
    Weekly returns over 5 years is the common practitioner choice (daily is noisy because of
    non-synchronous trading; monthly has too few points). Also reports a Blume-adjusted beta
    (0.67*raw + 0.33), reflecting the tendency of betas to revert towards 1.
    """
    df = pd.concat([stock_ret, market_ret], axis=1, join="inner").dropna()
    df.columns = ["s", "m"]
    df = df.iloc[-years * freq_per_year:]
    n = len(df)
    if n < 30:
        raise ValueError(f"Only {n} overlapping observations; need more history for a beta estimate.")
    x, y = df["m"].to_numpy(), df["s"].to_numpy()
    X = np.column_stack([np.ones(n), x])
    coef, *_ = np.linalg.lstsq(X, y, rcond=None)
    resid = y - X @ coef
    s2 = resid @ resid / (n - 2)
    se_beta = float(np.sqrt(s2 / ((x - x.mean()) ** 2).sum()))
    r2 = 1 - (resid @ resid) / ((y - y.mean()) ** 2).sum()
    beta = float(coef[1])
    return {"beta_raw": beta, "beta_blume": 0.67 * beta + 0.33, "alpha_per_period": float(coef[0]),
            "se_beta": se_beta, "r_squared": float(r2), "n_obs": n,
            "ci95": (beta - 1.96 * se_beta, beta + 1.96 * se_beta)}


# ----------------------------------------------------------------- risk-free rate
def get_risk_free(series_id: str = "DGS10", default: float | None = None, timeout: int = 15) -> float:
    """Latest 10Y Treasury yield from FRED's public CSV endpoint (no API key). Returns a decimal."""
    try:
        import requests
        url = f"https://fred.stlouisfed.org/graph/fredgraph.csv?id={series_id}"
        txt = requests.get(url, timeout=timeout).text
        s = pd.read_csv(io.StringIO(txt), index_col=0, parse_dates=True).iloc[:, 0]
        s = pd.to_numeric(s, errors="coerce").dropna()
        return float(s.iloc[-1]) / 100
    except Exception as e:  # noqa: BLE001
        if default is None:
            raise RuntimeError(f"FRED fetch failed ({e}); pass default=...") from e
        print(f"[market_data] FRED fetch failed ({e}); using default {default:.2%}")
        return default


# ----------------------------------------------------------------- snapshot
def market_snapshot(ticker: str, shares_override_m: float | None = None) -> dict:
    """
    Current price, shares, market cap. CAUTION for dual-class firms (Nike has Class A and B):
    verify share count against the 10-K cover page (dei:EntityCommonStockSharesOutstanding, sum of classes).
    Pass shares_override_m (millions) once verified.
    """
    import yfinance as yf
    t = yf.Ticker(ticker)
    price = None
    try:
        price = float(t.fast_info["last_price"])
    except Exception:  # noqa: BLE001
        pass
    info = {}
    try:
        info = t.info or {}
    except Exception:  # noqa: BLE001
        pass
    price = price or info.get("currentPrice") or info.get("regularMarketPrice")
    shares = shares_override_m or ((info.get("sharesOutstanding") or np.nan) / 1e6)
    return {"ticker": ticker, "price": price, "shares_m": shares,
            "market_cap_m": price * shares if price and shares == shares else np.nan,
            "retrieved_at": dt.datetime.now().isoformat(), "source": "yfinance",
            "shares_source": "override" if shares_override_m else "yfinance (verify vs 10-K)"}


# ----------------------------------------------------------------- performance statistics
def performance_stats(ret: pd.Series, rf_annual: float = 0.0, periods_per_year: int = 52) -> dict:
    r = ret.dropna()
    wealth = (1 + r).cumprod()
    ann_ret = wealth.iloc[-1] ** (periods_per_year / len(r)) - 1
    ann_vol = r.std(ddof=1) * np.sqrt(periods_per_year)
    dd = wealth / wealth.cummax() - 1
    ex = r - rf_annual / periods_per_year
    sharpe = ex.mean() / r.std(ddof=1) * np.sqrt(periods_per_year) if r.std(ddof=1) > 0 else np.nan
    return {"ann_return": float(ann_ret), "ann_vol": float(ann_vol), "sharpe": float(sharpe),
            "max_drawdown": float(dd.min()), "n_obs": int(len(r))}
