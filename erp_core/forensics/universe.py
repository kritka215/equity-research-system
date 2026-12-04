"""
Multi-Year Forensic Panel Orchestrator (company-agnostic).

Executes Beneish M-Score, Sloan Accruals, Piotroski F-Score, Altman Z-Score,
and Financial Reality Checks across a multi-company, multi-year panel.
"""
from __future__ import annotations

import pandas as pd

from .altman import compute_altman_panel
from .beneish import compute_beneish_panel
from .piotroski import compute_piotroski_panel
from .reality_checks import RealityCheckThresholds, run_reality_checks
from .sloan import compute_sloan_panel


def run_forensic_panel(
    panel_df: pd.DataFrame,
    thresholds: RealityCheckThresholds | None = None,
) -> dict[str, pd.DataFrame]:
    """
    Run all five forensic engines across every company in panel_df.
    """
    th = thresholds or RealityCheckThresholds()
    ben_list, sln_list, pio_list, alt_list, rc_list = [], [], [], [], []

    for ticker, grp in panel_df.groupby("ticker", sort=True):
        g = grp.sort_values("fiscal_year").reset_index(drop=True)
        alt_type = str(g["altman_type"].iloc[0]) if "altman_type" in g.columns else "non_manufacturing"
        meta = {"ticker": ticker, "company_name": g["company_name"].iloc[0], "sector": g["sector"].iloc[0]}

        b = compute_beneish_panel(g)
        if not b.empty:
            ben_list.append(b.assign(**meta))

        s = compute_sloan_panel(g)
        if not s.empty:
            sln_list.append(s.assign(**meta))

        p = compute_piotroski_panel(g)
        if not p.empty:
            pio_list.append(p.assign(**meta))

        a = compute_altman_panel(g, company_type=alt_type)
        if not a.empty:
            alt_list.append(a.assign(**meta))

        rc = run_reality_checks(g, ticker=str(ticker), thresholds=th)
        if not rc.empty:
            rc_list.append(rc.assign(company_name=meta["company_name"], sector=meta["sector"]))

    beneish_df = pd.concat(ben_list, ignore_index=True) if ben_list else pd.DataFrame()
    sloan_df = pd.concat(sln_list, ignore_index=True) if sln_list else pd.DataFrame()
    piotroski_df = pd.concat(pio_list, ignore_index=True) if pio_list else pd.DataFrame()
    altman_df = pd.concat(alt_list, ignore_index=True) if alt_list else pd.DataFrame()
    reality_df = pd.concat(rc_list, ignore_index=True) if rc_list else pd.DataFrame()

    # Merge into unified company-year summary panel
    merged = panel_df.copy()
    if not beneish_df.empty:
        merged = merged.merge(
            beneish_df[["ticker", "fiscal_year", "m_score", "screening_flag", "data_quality_status"]].rename(
                columns={"screening_flag": "beneish_flag", "data_quality_status": "beneish_dq"}
            ),
            on=["ticker", "fiscal_year"], how="left",
        )
    if not sloan_df.empty:
        merged = merged.merge(
            sloan_df[["ticker", "fiscal_year", "accrual_ratio", "cash_conversion", "cash_conversion_status", "high_accrual_streak_years"]],
            on=["ticker", "fiscal_year"], how="left",
        )
    if not piotroski_df.empty:
        merged = merged.merge(
            piotroski_df[["ticker", "fiscal_year", "f_score_total", "f_score_partial", "signals_available", "data_quality_status"]].rename(
                columns={"data_quality_status": "piotroski_dq"}
            ),
            on=["ticker", "fiscal_year"], how="left",
        )
    if not altman_df.empty:
        merged = merged.merge(
            altman_df[["ticker", "fiscal_year", "formulation", "z_score", "distress_zone", "data_quality_status"]].rename(
                columns={"data_quality_status": "altman_dq"}
            ),
            on=["ticker", "fiscal_year"], how="left",
        )

    if not reality_df.empty:
        rc_cnt = reality_df.groupby(["ticker", "fiscal_year"]).size().rename("reality_check_flag_count").reset_index()
        merged = merged.merge(rc_cnt, on=["ticker", "fiscal_year"], how="left")
        merged["reality_check_flag_count"] = merged["reality_check_flag_count"].fillna(0).astype(int)
    else:
        merged["reality_check_flag_count"] = 0

    return {
        "panel": merged,
        "beneish": beneish_df,
        "sloan": sloan_df,
        "piotroski": piotroski_df,
        "altman": altman_df,
        "reality_checks": reality_df,
    }
