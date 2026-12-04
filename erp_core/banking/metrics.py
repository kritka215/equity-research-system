"""
Banking Performance Metrics (NIM, ROA, ROE, ROTCE, Cost-to-Income, Credit Quality, CET1).
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _safe_div(num: pd.Series, den: pd.Series) -> pd.Series:
    return num / den.replace(0, np.nan)


def compute_banking_performance(df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute core banking performance metrics from normalized bank statements
    indexed by fiscal_year (USD millions).
    """
    out = pd.DataFrame(index=df.index)
    nii = df["net_interest_income"]
    non_ii = df["non_interest_income"]
    tot_rev = nii + non_ii
    opex = df["non_interest_expense"]
    pcl = df["provision_for_credit_losses"]
    ni_common = df["net_income_common"]
    ni_tot = df["net_income"]
    assets = df["total_assets"]
    loans = df["loans_net"]
    deposits = df["deposits"]
    common_eq = df["common_equity"]
    tce = df["tangible_common_equity"]

    avg_assets = (assets + assets.shift(1)) / 2.0
    avg_common_eq = (common_eq + common_eq.shift(1)) / 2.0
    avg_tce = (tce + tce.shift(1)) / 2.0
    avg_loans = (loans + loans.shift(1)) / 2.0

    out["net_interest_income"] = nii
    out["non_interest_income"] = non_ii
    out["total_revenue"] = tot_rev
    out["non_interest_expense"] = opex
    out["provision_for_credit_losses"] = pcl
    out["net_income_common"] = ni_common
    out["total_assets"] = assets
    out["loans_net"] = loans
    out["deposits"] = deposits
    out["common_equity"] = common_eq
    out["tangible_common_equity"] = tce

    out["nim_on_avg_assets"] = _safe_div(nii, avg_assets)
    out["nii_to_avg_loans"] = _safe_div(nii, avg_loans)
    out["roa"] = _safe_div(ni_tot, avg_assets)
    out["roe"] = _safe_div(ni_common, avg_common_eq)
    out["rotce"] = _safe_div(ni_common, avg_tce)
    out["cost_to_income_ratio"] = _safe_div(opex, tot_rev)
    out["provision_to_loans"] = _safe_div(pcl, loans)
    out["loans_to_deposits"] = _safe_div(loans, deposits)
    if "allowance_for_credit_losses" in df.columns and "loans_gross" in df.columns:
        out["allowance_to_gross_loans"] = _safe_div(df["allowance_for_credit_losses"], df["loans_gross"])
    else:
        out["allowance_to_gross_loans"] = np.nan

    if "cet1_ratio" in df.columns:
        out["cet1_ratio"] = df["cet1_ratio"]
    else:
        out["cet1_ratio"] = np.nan
    return out
