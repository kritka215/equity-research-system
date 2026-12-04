"""Modular financial signal registry and forward-return IC validation."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from erp_core.macro import benjamini_hochberg


@dataclass(frozen=True)
class SignalSpec:
    """Formal specification for a testable investment signal."""

    signal_name: str
    family: str
    hypothesis: str
    expected_direction: int
    source_phase: str
    confounders: str


SIGNAL_REGISTRY: dict[str, SignalSpec] = {
    "momentum_12_1": SignalSpec(
        signal_name="momentum_12_1",
        family="Market",
        hypothesis="Intermediate winners outperform losers over the subsequent month.",
        expected_direction=1,
        source_phase="Phase 9 / Market",
        confounders="Momentum crashes, macro regime shifts",
    ),
    "low_volatility_60d": SignalSpec(
        signal_name="low_volatility_60d",
        family="Market",
        hypothesis="Lower trailing volatility stocks deliver superior risk-adjusted returns.",
        expected_direction=1,
        source_phase="Phase 9 / Market",
        confounders="Rate sensitivity, sector tilt",
    ),
    "quality_piotroski": SignalSpec(
        signal_name="quality_piotroski",
        family="Forensic",
        hypothesis="Higher Piotroski F-Score firms outperform lower-quality peers.",
        expected_direction=1,
        source_phase="Phase 7",
        confounders="Annual 10-K lag",
    ),
    "accruals_sloan": SignalSpec(
        signal_name="accruals_sloan",
        family="Forensic",
        hypothesis="Firms with lower balance-sheet accruals have more persistent earnings and higher future returns.",
        expected_direction=1,
        source_phase="Phase 7",
        confounders="Working capital seasonality, M&A",
    ),
    "value_earnings_yield": SignalSpec(
        signal_name="value_earnings_yield",
        family="Financial Statement",
        hypothesis="Higher earnings-yield firms earn a value premium over expensive peers.",
        expected_direction=1,
        source_phase="Phase 7",
        confounders="Cyclical peak earnings, growth-rate dispersion",
    ),
    "investment_asset_growth": SignalSpec(
        signal_name="investment_asset_growth",
        family="Financial Statement",
        hypothesis="Conservative asset-growth firms outperform aggressive asset-expanding firms.",
        expected_direction=1,
        source_phase="Phase 7",
        confounders="Organic CapEx vs M&A",
    ),
    "nlp_mda_tone_delta": SignalSpec(
        signal_name="nlp_mda_tone_delta",
        family="NLP (Exploratory)",
        hypothesis="Positive YoY MD&A net tone shifts signal improving management outlook (12-company subset).",
        expected_direction=1,
        source_phase="Phase 8",
        confounders="Small 12-company sample (2023-2026); FinBERT unavailable",
    ),
}


def build_nlp_exploratory_signals(
    sentiment_timeline_df: pd.DataFrame,
    calendar_sessions: pd.DatetimeIndex,
    rebalance_dates: pd.DatetimeIndex,
) -> pd.DataFrame:
    """Align Phase 8 MD&A 10-K tone deltas strictly by filing_date + 1 trading day (exploratory)."""
    if sentiment_timeline_df.empty:
        return pd.DataFrame()

    sub = sentiment_timeline_df[
        (sentiment_timeline_df["form_type"] == "10-K")
        & (sentiment_timeline_df["section_code"] == "Item 7")
        & (sentiment_timeline_df["lm_net_tone_delta"].notna())
    ].copy()
    if sub.empty:
        return pd.DataFrame()

    sub["filing_dt"] = pd.to_datetime(sub["filing_date"]).dt.normalize()
    sub["available_date"] = sub["filing_dt"].apply(
        lambda d: calendar_sessions[calendar_sessions.searchsorted(d, side="right")]
        if calendar_sessions.searchsorted(d, side="right") < len(calendar_sessions)
        else pd.NaT
    )
    sub = sub.dropna(subset=["available_date"]).sort_values(["ticker", "available_date"])

    rows: list[dict[str, Any]] = []
    for dt in rebalance_dates:
        avail = sub[sub["available_date"] <= dt]
        if avail.empty:
            continue
        latest = avail.groupby("ticker", as_index=False).last()
        for _, r in latest.iterrows():
            rows.append(
                {
                    "date": dt,
                    "ticker": r["ticker"],
                    "signal_name": "nlp_mda_tone_delta",
                    "signal_value": float(r["lm_net_tone_delta"]),
                    "available_date": r["available_date"],
                }
            )
    return pd.DataFrame(rows)


def evaluate_signal_ic(
    signal_panel: pd.DataFrame,
    ret_panel: pd.DataFrame,
    forward_days: int = 21,
) -> pd.DataFrame:
    """Compute cross-sectional Spearman rank IC vs strictly future `forward_days` returns."""
    if signal_panel.empty:
        return pd.DataFrame()

    cum_idx = (1.0 + ret_panel.fillna(0.0)).cumprod()
    ic_rows: list[dict[str, Any]] = []

    sig_col = "signal_name" if "signal_name" in signal_panel.columns else "factor_name"
    val_col = "signal_value" if "signal_value" in signal_panel.columns else "factor_value"

    for sname, sgrp in signal_panel.groupby(sig_col):
        ics: list[float] = []
        n_obs_list: list[int] = []
        for dt, dgrp in sgrp.groupby("date"):
            dt_ts = pd.Timestamp(dt)
            if dt_ts not in cum_idx.index:
                continue
            pos = int(cum_idx.index.get_loc(dt_ts))
            # Strictly future return: from t+1 to t+forward_days (since execution is t+1)
            if pos + 1 + forward_days >= len(cum_idx):
                continue
            fwd_ret = cum_idx.iloc[pos + 1 + forward_days] / cum_idx.iloc[pos + 1] - 1.0
            merged = dgrp[["ticker", val_col]].dropna().copy()
            merged["fwd"] = merged["ticker"].map(fwd_ret.to_dict())
            merged = merged.dropna()
            if len(merged) >= 6:
                rho, _ = stats.spearmanr(merged[val_col], merged["fwd"])
                if pd.notna(rho):
                    ics.append(float(rho))
                    n_obs_list.append(len(merged))

        if len(ics) >= 3:
            arr = np.array(ics)
            mean_ic = float(arr.mean())
            se_ic = float(arr.std(ddof=1) / np.sqrt(len(arr)))
            t_stat = mean_ic / se_ic if se_ic > 0 else np.nan
            p_val = float(2.0 * (1.0 - stats.t.cdf(abs(t_stat), df=len(arr) - 1))) if pd.notna(t_stat) else np.nan
        else:
            mean_ic = t_stat = p_val = np.nan

        ic_rows.append(
            {
                "signal_name": sname,
                "periods_evaluated": len(ics),
                "avg_cross_section_n": float(np.mean(n_obs_list)) if n_obs_list else 0.0,
                "mean_rank_ic": mean_ic,
                "ic_t_stat": t_stat,
                "p_value": p_val,
            }
        )

    out = pd.DataFrame(ic_rows)
    valid = out["p_value"].notna()
    out["bh_q_value"] = np.nan
    if valid.any():
        out.loc[valid, "bh_q_value"] = benjamini_hochberg(out.loc[valid, "p_value"].to_numpy())
    return out
