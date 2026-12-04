"""
Residual Income Valuation Model for Banks (Equity-Side Valuation).

V_0 = BV_0 + Sum_{t=1..H} (NI_t - Ke * BV_{t-1}) / (1 + Ke)^t
           + [BV_H * (ROE_term - Ke) / (Ke - g)] / (1 + Ke)^H
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def residual_income_valuation(
    bv_0: float,
    shares_m: float,
    ke: float,
    forecast_roe: list[float],
    payout_ratio: float,
    terminal_roe: float,
    terminal_growth: float,
    start_year: int = 2026,
) -> dict:
    if ke <= terminal_growth:
        raise ValueError(f"Cost of equity ({ke:.4f}) must exceed terminal growth ({terminal_growth:.4f}).")

    rows = []
    bv_prev = float(bv_0)
    pv_ri_sum = 0.0
    for i, roe_t in enumerate(forecast_roe, start=1):
        yr = start_year + i - 1
        ni_t = bv_prev * float(roe_t)
        dist_t = ni_t * float(payout_ratio)
        bv_end = bv_prev + ni_t - dist_t
        eq_charge = bv_prev * float(ke)
        ri_t = ni_t - eq_charge
        df_t = 1.0 / ((1.0 + float(ke)) ** i)
        pv_ri_t = ri_t * df_t
        pv_ri_sum += pv_ri_t
        rows.append({
            "year": yr,
            "bv_beg": round(bv_prev, 1),
            "roe": round(float(roe_t), 4),
            "net_income": round(ni_t, 1),
            "capital_distributed": round(dist_t, 1),
            "bv_end": round(bv_end, 1),
            "equity_charge": round(eq_charge, 1),
            "residual_income": round(ri_t, 1),
            "pv_residual_income": round(pv_ri_t, 1),
        })
        bv_prev = bv_end

    horizon = len(forecast_roe)
    ri_term_yr1 = bv_prev * (float(terminal_roe) - float(ke))
    terminal_ri = ri_term_yr1 / (float(ke) - float(terminal_growth))
    pv_terminal_ri = terminal_ri / ((1.0 + float(ke)) ** horizon)

    equity_value = float(bv_0) + pv_ri_sum + pv_terminal_ri
    value_per_share = equity_value / float(shares_m)

    return {
        "bv_0": float(bv_0),
        "ke": float(ke),
        "terminal_roe": float(terminal_roe),
        "terminal_growth": float(terminal_growth),
        "pv_ri_explicit": float(pv_ri_sum),
        "pv_terminal_ri": float(pv_terminal_ri),
        "equity_value": float(equity_value),
        "value_per_share": float(value_per_share),
        "implied_p_bv": float(equity_value / float(bv_0)),
        "schedule": pd.DataFrame(rows),
    }


def sensitivity_ke_roe(
    bv_0: float,
    shares_m: float,
    ke_center: float,
    forecast_roe: list[float],
    payout_ratio: float,
    terminal_roe_center: float,
    terminal_growth: float,
    start_year: int = 2026,
) -> pd.DataFrame:
    """5x5 sensitivity grid of per-share value across Ke and Terminal ROE."""
    ke_vals = [round(ke_center + d, 4) for d in (-0.010, -0.005, 0.0, 0.005, 0.010)]
    roe_vals = [round(terminal_roe_center + d, 4) for d in (-0.020, -0.010, 0.0, 0.010, 0.020)]
    grid = pd.DataFrame(index=ke_vals, columns=roe_vals, dtype=float)
    grid.index.name = "Ke"
    grid.columns.name = "terminal_roe"
    for k in ke_vals:
        for r in roe_vals:
            res = residual_income_valuation(
                bv_0=bv_0, shares_m=shares_m, ke=k,
                forecast_roe=forecast_roe, payout_ratio=payout_ratio,
                terminal_roe=r, terminal_growth=terminal_growth, start_year=start_year,
            )
            grid.loc[k, r] = round(res["value_per_share"], 2)
    return grid
