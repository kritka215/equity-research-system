"""Chronological guidance tracking and revision classification."""

from __future__ import annotations

import pandas as pd


def build_guidance_timeline(guidance_df: pd.DataFrame) -> pd.DataFrame:
    """Track guidance revisions over time across comparable (ticker, metric, target_horizon, unit)."""
    if guidance_df.empty:
        return guidance_df.copy()

    df = guidance_df.sort_values(
        ["ticker", "metric", "target_horizon", "filing_date", "period_end"]
    ).reset_index(drop=True)

    revisions: list[str] = []
    deltas: list[float] = []

    prev_key = None
    prev_mid = None
    prev_low = None
    prev_high = None

    for _, row in df.iterrows():
        key = (row["ticker"], row["metric"], row["target_horizon"], row["unit"])
        mid = row["midpoint_value"]
        low = row["low_value"]
        high = row["high_value"]

        if key != prev_key or pd.isna(mid) or prev_mid is None or pd.isna(prev_mid):
            rev = "initiated" if pd.notna(mid) else "qualitative_update"
            delta = float("nan")
        else:
            delta = float(mid - prev_mid)
            tol = max(abs(prev_mid) * 0.005, 1e-6)
            if delta > tol:
                rev = "raised"
            elif delta < -tol:
                rev = "lowered"
            else:
                # Midpoint unchanged; check range width
                prev_w = (prev_high - prev_low) if (pd.notna(prev_high) and pd.notna(prev_low)) else 0.0
                curr_w = (high - low) if (pd.notna(high) and pd.notna(low)) else 0.0
                if curr_w < prev_w - tol:
                    rev = "narrowed"
                elif curr_w > prev_w + tol:
                    rev = "widened"
                else:
                    rev = "reiterated"

        revisions.append(rev)
        deltas.append(delta)
        prev_key = key
        if pd.notna(mid):
            prev_mid = mid
            prev_low = low
            prev_high = high

    df["revision_status"] = revisions
    df["midpoint_delta"] = deltas
    return df
