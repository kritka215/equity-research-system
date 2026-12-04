"""Portfolio construction, weighting, and constraint enforcement for Phase 9."""

from __future__ import annotations

import numpy as np
import pandas as pd


def _cap_and_normalize(weights: pd.Series, target_sum: float, max_weight: float) -> pd.Series:
    if weights.empty or weights.abs().sum() == 0:
        return weights
    w = weights.copy().astype(float)
    w = w / w.sum() * target_sum
    # Iterative cap redistribution
    for _ in range(10):
        over = w.abs() > max_weight
        if not over.any():
            break
        sign = np.sign(target_sum)
        excess = (w[over] - sign * max_weight).sum()
        w[over] = sign * max_weight
        under = ~over
        if under.any() and w[under].abs().sum() > 0:
            w[under] = w[under] + excess * (w[under] / w[under].sum())
        else:
            break
    return w


def build_target_weights_by_date(
    bucketed_df: pd.DataFrame,
    mode: str = "long_only",
    weight_scheme: str = "equal",
    max_weight: float = 0.25,
) -> dict[pd.Timestamp, dict[str, float]]:
    """Build target portfolio weights per formation date from quantile-bucketed scores."""
    targets: dict[pd.Timestamp, dict[str, float]] = {}
    if bucketed_df.empty:
        return targets

    for dt, grp in bucketed_df.groupby("date", sort=True):
        valid = grp.dropna(subset=["bucket", "factor_value" if "factor_value" in grp.columns else "signal_value"])
        if valid.empty:
            continue
        top_b = valid["bucket"].max()
        bot_b = valid["bucket"].min()

        long_df = valid[valid["bucket"] == top_b].copy()
        if long_df.empty:
            continue

        if weight_scheme == "rank":
            val_col = "factor_value" if "factor_value" in long_df.columns else "signal_value"
            raw_l = long_df.set_index("ticker")[val_col].rank(method="first")
        else:
            raw_l = pd.Series(1.0, index=long_df["ticker"].values)
        w_long = _cap_and_normalize(raw_l, target_sum=1.0, max_weight=max_weight)

        combined = w_long.to_dict()
        if mode == "long_short" and top_b > bot_b:
            short_df = valid[valid["bucket"] == bot_b].copy()
            if not short_df.empty:
                raw_s = pd.Series(1.0, index=short_df["ticker"].values)
                w_short = _cap_and_normalize(raw_s, target_sum=-1.0, max_weight=max_weight)
                for t, val in w_short.items():
                    combined[t] = combined.get(t, 0.0) + float(val)

        targets[pd.Timestamp(dt).normalize()] = combined
    return targets
