"""
Reusable Technology & Enterprise Software / Cloud Analytical & Forecasting Engine.

Company-agnostic: operates on canonical history + technology supplemental
disclosures (R&D, S&M, G&A, SBC, Deferred Revenue / Contract Liabilities, RPO,
Goodwill, Intangibles) without any company-specific hardcoding.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from erp_core.forecast import Assumptions


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    return num / den.replace(0, np.nan)


def analyze_technology_economics(
    canon_hist: pd.DataFrame,
    tech_disc: pd.DataFrame,
) -> pd.DataFrame:
    """
    Compute technology-specific revenue quality, cost intensity, capital
    efficiency, and SBC-adjusted cash flow metrics.

    Parameters
    ----------
    canon_hist : DataFrame indexed by fiscal_year with canonical columns.
    tech_disc  : DataFrame indexed by fiscal_year with optional columns:
                 rd_expense, sales_marketing, general_admin,
                 contract_liability_current, contract_liability_noncurrent,
                 rpo, goodwill, intangibles_net, cloud_revenue.
    """
    df = canon_hist.join(tech_disc, how="left", rsuffix="_sup")
    rev = df["revenue"]
    gp = df["gross_profit"]
    ebit = df["operating_income"]
    cfo = df["cfo"]
    capex = df["capex"].abs()
    fcf = cfo - capex
    sbc = df["sbc"].fillna(0.0) if "sbc" in df.columns else pd.Series(0.0, index=df.index)

    out = pd.DataFrame(index=df.index)
    out["revenue"] = rev
    out["revenue_yoy"] = rev.pct_change()
    out["gross_margin"] = _safe_div(gp, rev)
    out["operating_margin"] = _safe_div(ebit, rev)
    out["da_pct_revenue"] = _safe_div(df["da"], rev)
    out["capex_pct_revenue"] = _safe_div(capex, rev)

    # Expense decomposition (preserve NaN/unavailable where not disclosed)
    for src_col, out_col in [
        ("rd_expense", "rd_pct_revenue"),
        ("sales_marketing", "sm_pct_revenue"),
        ("general_admin", "ga_pct_revenue"),
    ]:
        if src_col in df.columns:
            out[src_col] = df[src_col]
            out[out_col] = _safe_div(df[src_col], rev)
        else:
            out[src_col] = np.nan
            out[out_col] = np.nan

    # Deferred revenue / contract liabilities & RPO
    cl_cur = df["contract_liability_current"] if "contract_liability_current" in df.columns else pd.Series(np.nan, index=df.index)
    cl_non = df["contract_liability_noncurrent"] if "contract_liability_noncurrent" in df.columns else pd.Series(0.0, index=df.index)
    out["deferred_revenue_total"] = cl_cur + cl_non.fillna(0.0)
    out["deferred_revenue_pct_rev"] = _safe_div(out["deferred_revenue_total"], rev)
    out["deferred_revenue_change"] = out["deferred_revenue_total"].diff()
    out["deferred_rev_change_pct_rev"] = _safe_div(out["deferred_revenue_change"], rev)

    if "rpo" in df.columns:
        out["rpo"] = df["rpo"]
        out["rpo_yoy"] = df["rpo"].pct_change()
        out["rpo_to_revenue"] = _safe_div(df["rpo"], rev)
    else:
        out["rpo"] = np.nan
        out["rpo_yoy"] = np.nan
        out["rpo_to_revenue"] = np.nan

    if "cloud_revenue" in df.columns:
        out["cloud_revenue"] = df["cloud_revenue"]
        out["cloud_share"] = _safe_div(df["cloud_revenue"], rev)
        out["cloud_yoy"] = df["cloud_revenue"].pct_change()
    else:
        out["cloud_revenue"] = np.nan
        out["cloud_share"] = np.nan
        out["cloud_yoy"] = np.nan

    # SBC & cash conversion (explicitly tracks SBC economic cost & dilution offset)
    out["sbc"] = sbc
    out["sbc_pct_revenue"] = _safe_div(sbc, rev)
    out["fcf"] = fcf
    out["fcf_margin"] = _safe_div(fcf, rev)
    out["fcf_ex_sbc"] = fcf - sbc
    out["fcf_ex_sbc_margin"] = _safe_div(out["fcf_ex_sbc"], rev)
    out["sbc_pct_fcf"] = _safe_div(sbc, fcf)
    out["buybacks"] = df["buybacks"].abs() if "buybacks" in df.columns else 0.0
    out["dividends"] = df["dividends"].abs() if "dividends" in df.columns else 0.0
    out["buyback_to_sbc_ratio"] = _safe_div(out["buybacks"], sbc)
    out["cfo_to_net_income"] = _safe_div(cfo, df["net_income"])
    out["fcf_to_net_income"] = _safe_div(fcf, df["net_income"])

    # Goodwill & intangibles share of total assets
    if "goodwill" in df.columns:
        out["goodwill_pct_assets"] = _safe_div(df["goodwill"], df["total_assets"])
    if "intangibles_net" in df.columns:
        out["intangibles_pct_assets"] = _safe_div(df["intangibles_net"], df["total_assets"])

    return out


def compute_rd_capitalization_adjustment(
    canon_hist: pd.DataFrame,
    rd_series: pd.Series,
    amort_years: int = 5,
) -> pd.DataFrame:
    """
    Analytical R&D capitalization bridge (Damodaran-style straight-line amortization).
    Kept strictly separate from US GAAP reported financial statements.

    Returns year-by-year reconciliation:
      reported_ebit -> rd_amortization -> rd_ebit_adjustment -> adjusted_ebit
      reported_invested_capital -> unamortized_rd_asset -> adjusted_invested_capital
    """
    years = list(canon_hist.index)
    rd = rd_series.reindex(years).astype(float)
    n = len(years)
    unamortized = np.zeros(n)
    rd_amort = np.zeros(n)

    for i in range(n):
        # Amortize prior cohorts straight-line over amort_years
        amort_i = 0.0
        asset_i = rd.iloc[i] if pd.notna(rd.iloc[i]) else 0.0
        for lag in range(1, min(i + 1, amort_years + 1)):
            prior_rd = rd.iloc[i - lag] if pd.notna(rd.iloc[i - lag]) else 0.0
            amort_i += prior_rd / amort_years
            rem_frac = max(0.0, (amort_years - lag) / amort_years)
            asset_i += prior_rd * rem_frac
        rd_amort[i] = amort_i
        unamortized[i] = asset_i

    rep_ebit = canon_hist["operating_income"].astype(float)
    tax_eff = (canon_hist["tax_expense"] / canon_hist["pretax_income"].replace(0, np.nan)).clip(0.0, 0.5).fillna(0.21)
    rep_nopat = rep_ebit * (1.0 - tax_eff)
    ebit_adj = rd - rd_amort
    adj_ebit = rep_ebit + ebit_adj
    adj_nopat = rep_nopat + ebit_adj  # R&D tax shield already in GAAP taxes

    rep_ic = (
        canon_hist["equity"]
        + canon_hist["current_debt"]
        + canon_hist["long_term_debt"]
        - canon_hist["cash"]
        - canon_hist["short_term_investments"]
    )
    adj_ic = rep_ic + unamortized
    rep_ic_avg = (rep_ic + rep_ic.shift(1)) / 2.0
    adj_ic_avg = (adj_ic + adj_ic.shift(1)) / 2.0
    rep_roic_ye = _safe_div(rep_nopat, rep_ic)
    adj_roic_ye = _safe_div(adj_nopat, adj_ic)

    return pd.DataFrame(
        {
            "reported_ebit": rep_ebit,
            "rd_expense": rd,
            "implied_rd_amortization": rd_amort,
            "ebit_adjustment": ebit_adj,
            "adjusted_ebit": adj_ebit,
            "reported_nopat": rep_nopat,
            "adjusted_nopat": adj_nopat,
            "reported_invested_capital": rep_ic,
            "unamortized_rd_asset": unamortized,
            "adjusted_invested_capital": adj_ic,
            "reported_roic_year_end_ic": rep_roic_ye,
            "rd_adjusted_roic_year_end_ic": adj_roic_ye,
            "reported_roic_avg_ic": _safe_div(rep_nopat, rep_ic_avg),
            "rd_adjusted_roic_avg_ic": _safe_div(adj_nopat, adj_ic_avg),
            "reported_roic": rep_roic_ye,
            "rd_adjusted_roic": adj_roic_ye,
        },
        index=canon_hist.index,
    )


def build_tech_forecast_drivers(
    horizon: int,
    segment_growth: dict[str, list[float]] | None = None,
    segment_weights: dict[str, float] | None = None,
    revenue_growth: list[float] | float | None = None,
    gross_margin: list[float] | float = 0.68,
    rd_pct: list[float] | float = 0.12,
    sm_pct: list[float] | float = 0.09,
    ga_pct: list[float] | float = 0.03,
    da_pct: list[float] | float = 0.10,
    capex_pct: list[float] | float = 0.18,
    sbc_pct: list[float] | float = 0.04,
    tax_rate: float = 0.18,
    dso: float = 70.0,
    dio: float = 4.0,
    dpo: float = 95.0,
    payout_ratio: float = 0.25,
    buyback_pct_ni: float = 0.20,
    net_borrowing: float = 0.0,
    share_change: float = -0.005,
    interest_rate_debt: float = 0.045,
    interest_yield_cash: float = 0.04,
) -> Assumptions:
    """
    Compile technology-specific drivers (segment growth, R&D + S&M + G&A
    opex decomposition, SBC, cloud CapEx) into erp_core.forecast.Assumptions.
    """
    def _expand(v: list[float] | float) -> list[float]:
        if isinstance(v, (list, tuple)):
            if len(v) != horizon:
                raise ValueError(f"Expected length {horizon}, got {len(v)}")
            return [float(x) for x in v]
        return [float(v)] * horizon

    if revenue_growth is not None:
        rev_g = _expand(revenue_growth)
    elif segment_growth and segment_weights:
        rev_g = []
        w_sum = sum(segment_weights.values())
        for t in range(horizon):
            g_t = sum(segment_weights[seg] * segment_growth[seg][t] for seg in segment_weights) / w_sum
            rev_g.append(round(float(g_t), 6))
    else:
        raise ValueError("Provide either revenue_growth or segment_growth + segment_weights.")

    rd_v = _expand(rd_pct)
    sm_v = _expand(sm_pct)
    ga_v = _expand(ga_pct)
    opex_total = [round(rd_v[i] + sm_v[i] + ga_v[i], 6) for i in range(horizon)]

    return Assumptions(
        horizon=horizon,
        revenue_growth=rev_g,
        gross_margin=_expand(gross_margin),
        sga_pct=opex_total,
        da_pct=_expand(da_pct),
        capex_pct=_expand(capex_pct),
        tax_rate=tax_rate,
        dso=dso,
        dio=dio,
        dpo=dpo,
        payout_ratio=payout_ratio,
        buyback_pct_ni=buyback_pct_ni,
        sbc_pct=_expand(sbc_pct),
        net_borrowing=net_borrowing,
        share_change=share_change,
        interest_rate_debt=interest_rate_debt,
        interest_yield_cash=interest_yield_cash,
    )
