"""Return, excess-return, and risk-free rate calculations for Phase 9."""

from __future__ import annotations

import numpy as np
import pandas as pd


def compute_simple_returns(price_panel: pd.DataFrame) -> pd.DataFrame:
    """Compute daily simple returns preserving NaNs without forward-filling missing prices."""
    return price_panel.pct_change(fill_method=None)


def compute_log_returns(price_panel: pd.DataFrame) -> pd.DataFrame:
    """Compute daily log returns preserving NaNs."""
    ratio = price_panel / price_panel.shift(1)
    return np.log(ratio.where(ratio > 0))


def compute_cumulative_returns(returns: pd.Series | pd.DataFrame) -> pd.Series | pd.DataFrame:
    """Compute cumulative wealth index (starting at 1.0) from simple returns."""
    return (1.0 + returns.fillna(0.0)).cumprod()


def compute_rolling_returns(returns: pd.DataFrame, window: int) -> pd.DataFrame:
    """Compute trailing compounded simple returns over `window` trading days."""
    return (1.0 + returns).rolling(window=window, min_periods=window).apply(np.prod, raw=True) - 1.0


def build_daily_rf_from_fred(
    fred_df: pd.DataFrame,
    trading_index: pd.DatetimeIndex,
    rate_col: str = "DTB3",
    trading_days_per_year: int = 252,
) -> pd.Series:
    """Convert annualized % FRED Treasury yield series to daily risk-free return aligned to trading dates."""
    df = fred_df.copy()
    date_col = "observation_date" if "observation_date" in df.columns else df.columns[0]
    df[date_col] = pd.to_datetime(df[date_col]).dt.normalize()
    df[rate_col] = pd.to_numeric(df[rate_col], errors="coerce")
    s = df.dropna(subset=[rate_col]).set_index(date_col)[rate_col].sort_index()
    # Conservative 1-day publication lag + forward-fill across holidays/weekends
    s_shifted = s.shift(1)
    aligned_annual_pct = s_shifted.reindex(trading_index, method="ffill").bfill()
    annual_dec = aligned_annual_pct / 100.0
    daily_rf = (1.0 + annual_dec.clip(lower=-0.99)) ** (1.0 / trading_days_per_year) - 1.0
    daily_rf.name = "rf_daily"
    return daily_rf
