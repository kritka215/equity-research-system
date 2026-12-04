"""
Reusable Consumer Staples / FMCG Analytical & Forecasting Engine.

Company-agnostic: supports volume-price-mix (VPM) revenue decomposition,
advertising & promotion (A&P) intensity, employee cost intensity, input-cost
margin sensitivity, working capital efficiency, and FMCG forecast drivers.
Never invents undisclosed VPM components.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from erp_core.forecast import Assumptions


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    return num / den.replace(0, np.nan)


def compute_vpm_revenue_bridge(
    volume_growth: float | None,
    price_growth: float | None,
    mix_growth: float | None = 0.0,
) -> dict[str, float | str]:
    """
    Multiplicative Volume-Price-Mix (VPM) revenue growth decomposition:
      revenue_growth = (1 + volume) * (1 + price) * (1 + mix) - 1

    Returns status='unavailable' if volume or price is None (never fabricates).
    """
    if volume_growth is None or price_growth is None:
        return {
            "volume_growth": np.nan,
            "price_growth": np.nan,
            "mix_growth": np.nan,
            "implied_revenue_growth": np.nan,
            "status": "unavailable",
            "note": "Disclosed volume/price split unavailable; do not fabricate VPM.",
        }
    m = 0.0 if mix_growth is None else float(mix_growth)
    v = float(volume_growth)
    p = float(price_growth)
    total_g = (1.0 + v) * (1.0 + p) * (1.0 + m) - 1.0
    return {
        "volume_growth": round(v, 6),
        "price_growth": round(p, 6),
        "mix_growth": round(m, 6),
        "implied_revenue_growth": round(total_g, 6),
        "status": "calculated",
        "note": "Multiplicative VPM: (1+v)*(1+p)*(1+m)-1",
    }


def analyze_fmcg_economics(
    canon_hist: pd.DataFrame,
    fmcg_disc: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute FMCG-specific profitability, A&P intensity, working capital
    efficiency, and cash conversion metrics.
    """
    df = canon_hist.join(fmcg_disc, how="left", rsuffix="_sup")
    rev = df["revenue"]
    cogs = df["cost_of_revenue"]
    gp = df["gross_profit"]
    ebit = df["operating_income"]
    ebitda = ebit + df["da"]
    cfo = df["cfo"]
    capex = df["capex"].abs()
    fcf = cfo - capex

    out = pd.DataFrame(index=df.index)
    out["revenue"] = rev
    out["revenue_yoy"] = rev.pct_change()
    out["gross_margin"] = _safe_div(gp, rev)
    out["raw_material_cogs_pct"] = _safe_div(cogs, rev)
    out["ebitda_margin"] = _safe_div(ebitda, rev)
    out["ebit_margin"] = _safe_div(ebit, rev)
    out["capex_pct_revenue"] = _safe_div(capex, rev)
    out["da_pct_revenue"] = _safe_div(df["da"], rev)

    # Disclosed operating cost splits (preserve NaN where unavailable)
    for src_col, out_col in [
        ("advertising_promotion", "ap_pct_revenue"),
        ("employee_cost", "employee_cost_pct_revenue"),
        ("distribution_expense", "distribution_pct_revenue"),
    ]:
        if src_col in df.columns:
            out[src_col] = df[src_col]
            out[out_col] = _safe_div(df[src_col], rev)
        else:
            out[src_col] = np.nan
            out[out_col] = np.nan

    # Working capital & turnover
    out["dso"] = _safe_div(df["receivables"], rev) * 365.0
    out["dio"] = _safe_div(df["inventory"], cogs) * 365.0
    out["dpo"] = _safe_div(df["accounts_payable"], cogs) * 365.0
    out["ccc"] = out["dso"] + out["dio"] - out["dpo"]
    out["inventory_turnover"] = _safe_div(cogs, df["inventory"])
    out["asset_turnover"] = _safe_div(rev, df["total_assets"])

    # Cash conversion & dividend payout
    out["cfo_to_net_income"] = _safe_div(cfo, df["net_income"])
    out["fcf_margin"] = _safe_div(fcf, rev)
    out["fcf_to_net_income"] = _safe_div(fcf, df["net_income"])
    divs = df["dividends"].abs() if "dividends" in df.columns else pd.Series(0.0, index=df.index)
    out["dividend_payout_ratio"] = _safe_div(divs, df["net_income"])

    return out


def model_input_cost_sensitivity(
    base_revenue: float,
    base_cogs: float,
    base_ebit: float,
    cogs_shocks_bps: tuple[int, ...] = (-200, -100, 0, 100, 200, 300),
    pass_through_rates: tuple[float, ...] = (0.0, 0.5, 0.8),
) -> pd.DataFrame:
    """
    Model gross margin and EBIT margin impact of commodity/raw-material
    COGS shocks under varying pricing pass-through assumptions.
    """
    rows = []
    base_gm = (base_revenue - base_cogs) / base_revenue
    for bps in cogs_shocks_bps:
        shock_pct = bps / 10000.0
        cost_delta = base_cogs * shock_pct
        for pt in pass_through_rates:
            rev_new = base_revenue + cost_delta * pt
            cogs_new = base_cogs + cost_delta
            gp_new = rev_new - cogs_new
            ebit_new = base_ebit + (gp_new - (base_revenue - base_cogs))
            gm_new = gp_new / rev_new
            rows.append(
                {
                    "cogs_shock_bps": bps,
                    "pass_through_rate": pt,
                    "new_revenue": round(rev_new, 2),
                    "new_cogs": round(cogs_new, 2),
                    "new_gross_margin": round(gm_new, 4),
                    "gm_delta_bps": round((gm_new - base_gm) * 10000.0, 1),
                    "new_ebit_margin": round(ebit_new / rev_new, 4),
                }
            )
    return pd.DataFrame(rows)


def build_fmcg_forecast_drivers(
    horizon: int,
    volume_growth: list[float] | float | None = None,
    price_growth: list[float] | float | None = None,
    mix_growth: list[float] | float | None = None,
    revenue_growth: list[float] | float | None = None,
    gross_margin: list[float] | float = 0.51,
    ap_pct: list[float] | float = 0.11,
    other_sga_pct: list[float] | float = 0.19,
    da_pct: list[float] | float = 0.025,
    capex_pct: list[float] | float = 0.022,
    tax_rate: float = 0.255,
    dso: float = 20.0,
    dio: float = 48.0,
    dpo: float = 115.0,
    payout_ratio: float = 0.90,
    buyback_pct_ni: float = 0.0,
    net_borrowing: float = 0.0,
    share_change: float = 0.0,
    interest_rate_debt: float = 0.075,
    interest_yield_cash: float = 0.06,
) -> Assumptions:
    """
    Compile FMCG-specific operating drivers (Volume-Price-Mix, A&P + other SG&A,
    lean working capital) into erp_core.forecast.Assumptions.
    """
    def _expand(v: list[float] | float) -> list[float]:
        if isinstance(v, (list, tuple)):
            if len(v) != horizon:
                raise ValueError(f"Expected length {horizon}, got {len(v)}")
            return [float(x) for x in v]
        return [float(v)] * horizon

    if volume_growth is not None and price_growth is not None:
        v_arr = _expand(volume_growth)
        p_arr = _expand(price_growth)
        m_arr = _expand(0.0 if mix_growth is None else mix_growth)
        rev_g = [
            round((1.0 + v_arr[i]) * (1.0 + p_arr[i]) * (1.0 + m_arr[i]) - 1.0, 6)
            for i in range(horizon)
        ]
    elif revenue_growth is not None:
        rev_g = _expand(revenue_growth)
    else:
        raise ValueError("Provide either (volume_growth & price_growth) or revenue_growth.")

    ap_v = _expand(ap_pct)
    other_v = _expand(other_sga_pct)
    sga_total = [round(ap_v[i] + other_v[i], 6) for i in range(horizon)]

    return Assumptions(
        horizon=horizon,
        revenue_growth=rev_g,
        gross_margin=_expand(gross_margin),
        sga_pct=sga_total,
        da_pct=_expand(da_pct),
        capex_pct=_expand(capex_pct),
        tax_rate=tax_rate,
        dso=dso,
        dio=dio,
        dpo=dpo,
        payout_ratio=payout_ratio,
        buyback_pct_ni=buyback_pct_ni,
        sbc_pct=0.0,
        net_borrowing=net_borrowing,
        share_change=share_change,
        interest_rate_debt=interest_rate_debt,
        interest_yield_cash=interest_yield_cash,
    )
