"""Point-in-time cross-sectional factor research engine for Phase 9."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd

from erp_core.backtesting.point_in_time import get_as_of_fundamentals


@dataclass(frozen=True)
class FactorSpec:
    """Formal economic and methodological specification of a factor."""

    name: str
    family: str
    direction: int  # +1 = higher score is long leg, -1 = lower score is long leg
    rebalance_freq: str
    rationale: str
    limitation: str


FACTOR_REGISTRY: dict[str, FactorSpec] = {
    "momentum_12_1": FactorSpec(
        name="momentum_12_1",
        family="Momentum",
        direction=1,
        rebalance_freq="ME",
        rationale="Trailing 12-month return excluding most recent month captures intermediate trend persistence.",
        limitation="Exposed to momentum crashes at market turning points; survivor-universe conditional.",
    ),
    "momentum_6m": FactorSpec(
        name="momentum_6m",
        family="Momentum",
        direction=1,
        rebalance_freq="ME",
        rationale="Medium-horizon price momentum.",
        limitation="Higher turnover than 12-1M momentum.",
    ),
    "low_volatility_60d": FactorSpec(
        name="low_volatility_60d",
        family="Low Volatility",
        direction=1,  # stored as -vol so higher = lower volatility
        rebalance_freq="ME",
        rationale="Lower-volatility equities historically exhibit superior risk-adjusted returns (leverage aversion).",
        limitation="60-day window sensitive to regime shifts; 37-stock universe limits sector diversification.",
    ),
    "quality_piotroski": FactorSpec(
        name="quality_piotroski",
        family="Quality",
        direction=1,
        rebalance_freq="ME",
        rationale="Piotroski F-Score aggregates profitability, leverage/liquidity, and operating efficiency.",
        limitation="Updates only annually at 10-K filing_date + 1 trading day.",
    ),
    "profitability_roa": FactorSpec(
        name="profitability_roa",
        family="Profitability",
        direction=1,
        rebalance_freq="ME",
        rationale="Continuing net income / total assets measures capital efficiency.",
        limitation="Annual 10-K lag; cross-sector accounting differences.",
    ),
    "value_earnings_yield": FactorSpec(
        name="value_earnings_yield",
        family="Value",
        direction=1,
        rebalance_freq="ME",
        rationale="Point-in-time continuing net income / current market capitalization.",
        limitation="Annual 10-K numerator; excludes companies with missing/non-positive denominators if undefined.",
    ),
    "investment_asset_growth": FactorSpec(
        name="investment_asset_growth",
        family="Investment",
        direction=1,  # stored as -asset_growth so conservative investment ranks higher
        rebalance_freq="ME",
        rationale="Conservative asset growth (Cooper-Gulen-Schill) avoids over-investing firms.",
        limitation="Requires two consecutive annual 10-K filings available as of formation date.",
    ),
    "accruals_sloan": FactorSpec(
        name="accruals_sloan",
        family="Accruals",
        direction=1,  # stored as -sloan_accruals_ratio so lower accruals rank higher
        rebalance_freq="ME",
        rationale="Lower balance-sheet accruals indicate higher cash-backed earnings persistence.",
        limitation="Annual 10-K only; respects Phase 7 missing/quality exclusions.",
    ),
}


def compute_price_factors(
    price_panel: pd.DataFrame,
    ret_panel: pd.DataFrame,
    rebalance_dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Compute strictly trailing price-based factor scores at each rebalance_date."""
    rows: list[dict[str, Any]] = []
    cum_idx = (1.0 + ret_panel.fillna(0.0)).cumprod()

    for dt in rebalance_dates:
        if dt not in ret_panel.index:
            continue
        pos = int(ret_panel.index.get_loc(dt))
        for ticker in ret_panel.columns:
            # 12-1M momentum: t-252 to t-21
            mom_12_1 = np.nan
            if pos >= 252:
                p_end = cum_idx.iloc[pos - 21][ticker]
                p_start = cum_idx.iloc[pos - 252][ticker]
                if pd.notna(p_end) and pd.notna(p_start) and p_start > 0 and pd.notna(price_panel.iloc[pos][ticker]):
                    mom_12_1 = float(p_end / p_start - 1.0)

            # 6M momentum: t-126 to t
            mom_6m = np.nan
            if pos >= 126:
                p_end = cum_idx.iloc[pos][ticker]
                p_start = cum_idx.iloc[pos - 126][ticker]
                if pd.notna(p_end) and pd.notna(p_start) and p_start > 0 and pd.notna(price_panel.iloc[pos][ticker]):
                    mom_6m = float(p_end / p_start - 1.0)

            # 60d trailing low volatility (negated so higher = lower vol)
            low_vol = np.nan
            if pos >= 60:
                win = ret_panel[ticker].iloc[pos - 60 + 1 : pos + 1].dropna()
                if len(win) >= 45:
                    low_vol = -float(win.std(ddof=1) * np.sqrt(252.0))

            for fname, val in (
                ("momentum_12_1", mom_12_1),
                ("momentum_6m", mom_6m),
                ("low_volatility_60d", low_vol),
            ):
                rows.append(
                    {
                        "date": dt,
                        "ticker": ticker,
                        "factor_name": fname,
                        "factor_value": val,
                        "available_date": dt,
                    }
                )
    return pd.DataFrame(rows)


def compute_fundamental_factors(
    pit_panel_df: pd.DataFrame,
    unadj_close_panel: pd.DataFrame,
    rebalance_dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Compute strictly point-in-time annual fundamental/forensic factors as of each rebalance_date."""
    rows: list[dict[str, Any]] = []
    pit = pit_panel_df.copy()
    pit["available_date_dt"] = pd.to_datetime(pit["available_date"]).dt.normalize()

    for dt in rebalance_dates:
        as_of = get_as_of_fundamentals(pit, dt)
        if as_of.empty:
            continue

        # Build prior-year assets for investment_asset_growth strictly from available <= dt
        avail_hist = pit[pit["available_date_dt"] <= dt].sort_values(["ticker", "fiscal_year"])
        prev_assets_map = (
            avail_hist.groupby("ticker")["total_assets"]
            .apply(lambda s: float(s.iloc[-2]) if len(s) >= 2 and pd.notna(s.iloc[-2]) else np.nan)
            .to_dict()
        )

        for _, r in as_of.iterrows():
            t = r["ticker"]
            avail_dt = r["available_date_dt"]

            # Quality: Piotroski F-Score (respecting Phase 7 f_score_total)
            f_val = r.get("f_score_total")
            piotroski = float(f_val) if pd.notna(f_val) else np.nan

            # Profitability: ROA = net_income_continuing / total_assets
            ni = r.get("net_income_continuing")
            ta = r.get("total_assets")
            roa = float(ni / ta) if (pd.notna(ni) and pd.notna(ta) and float(ta) > 0) else np.nan

            # Value: Earnings yield using split-adjusted Close_t * (historical_shares * cum_split_factor)
            ey = np.nan
            if dt in unadj_close_panel.index and t in unadj_close_panel.columns:
                px = unadj_close_panel.loc[dt, t]
                sh = r.get("shares_ending") if pd.notna(r.get("shares_ending")) else r.get("shares_diluted")
                cf = r.get("cum_split_factor", 1.0)
                if pd.notna(px) and pd.notna(sh) and float(px) > 0 and float(sh) > 0 and pd.notna(ni):
                    mcap_approx = float(px) * float(sh) * (float(cf) if pd.notna(cf) and float(cf) > 0 else 1.0)
                    if mcap_approx > 0:
                        ey = float(ni) / mcap_approx

            # Investment: Conservative asset growth (-YoY asset growth)
            inv_score = np.nan
            prev_ta = prev_assets_map.get(t, np.nan)
            if pd.notna(ta) and pd.notna(prev_ta) and prev_ta > 0:
                inv_score = -(float(ta) / prev_ta - 1.0)

            # Accruals: -accrual_ratio (respecting Phase 7 availability)
            acc_val = r.get("accrual_ratio")
            acc_score = -float(acc_val) if pd.notna(acc_val) else np.nan

            for fname, val in (
                ("quality_piotroski", piotroski),
                ("profitability_roa", roa),
                ("value_earnings_yield", ey),
                ("investment_asset_growth", inv_score),
                ("accruals_sloan", acc_score),
            ):
                rows.append(
                    {
                        "date": dt,
                        "ticker": t,
                        "factor_name": fname,
                        "factor_value": val,
                        "available_date": avail_dt,
                    }
                )
    return pd.DataFrame(rows)


def assign_quantile_buckets(
    scores_df: pd.DataFrame,
    n_buckets: int = 3,
    min_eligible: int = 9,
) -> pd.DataFrame:
    """Rank eligible securities into terciles/quartiles (never 10 deciles on small universe)."""
    if n_buckets > 5:
        raise ValueError("n_buckets > 5 is prohibited on the 37-company universe; use terciles (3) or quartiles (4).")
    if scores_df.empty:
        return scores_df.copy()

    out_parts = []
    for (dt, fname), grp in scores_df.groupby(["date", "factor_name"], sort=True):
        g = grp.copy()
        valid = g["factor_value"].notna()
        n_elig = int(valid.sum())
        g["eligible_count"] = n_elig
        g["bucket"] = np.nan
        if n_elig >= min_eligible:
            ranks = g.loc[valid, "factor_value"].rank(method="first")
            g.loc[valid, "bucket"] = pd.qcut(ranks, q=n_buckets, labels=range(1, n_buckets + 1)).astype(float)
        out_parts.append(g)
    return pd.concat(out_parts, ignore_index=True)
