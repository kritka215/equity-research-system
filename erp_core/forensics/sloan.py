"""
Sloan Cash-Flow-Based Accrual Quality Engine (company-agnostic).

Measures:
  - Accrual Ratio = (NI_continuing - CFO) / Average Total Assets
  - Cash Conversion = CFO / NI_continuing (marked not_meaningful if NI_continuing <= 0)
  - Earnings vs CFO divergence (NI growth, CFO growth, growth spread, CFO - NI)
  - Cumulative Cash Conversion = Sum(CFO) / Sum(NI_continuing)
  - Multi-year positive accrual persistence (accrual_ratio > 0.05)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import (
    STATUS_INVALID_DENOMINATOR,
    STATUS_MISSING_INPUT,
    STATUS_VALID,
    is_valid_num,
    safe_div,
    safe_growth,
)

HIGH_ACCRUAL_THRESHOLD = 0.05


def compute_sloan_panel(df: pd.DataFrame) -> pd.DataFrame:
    d = df.sort_values("fiscal_year").reset_index(drop=True)
    rows = []
    cum_cfo = 0.0
    cum_ni = 0.0
    cum_valid = True
    pos_streak = 0

    for i in range(len(d)):
        curr = d.iloc[i]
        fy = int(curr["fiscal_year"])
        ni_cont = curr.get("net_income_continuing")
        if not is_valid_num(ni_cont):
            ni_cont = curr.get("net_income")
        ni_tot = curr.get("net_income")
        cfo = curr.get("cfo")
        ta = curr.get("total_assets")

        avg_ta = np.nan
        if i > 0 and (fy - int(d.iloc[i - 1]["fiscal_year"]) == 1):
            ta_prev = d.iloc[i - 1].get("total_assets")
            if is_valid_num(ta) and is_valid_num(ta_prev):
                avg_ta = (float(ta) + float(ta_prev)) / 2.0

        # A. Accrual Ratio = (NI_continuing - CFO) / Avg Total Assets
        if is_valid_num(ni_cont) and is_valid_num(cfo) and is_valid_num(avg_ta):
            acc_ratio, st_acc = safe_div(float(ni_cont) - float(cfo), avg_ta, allow_negative_den=False)
            cfo_minus_ni = float(cfo) - float(ni_cont)
        else:
            acc_ratio = np.nan
            st_acc = STATUS_MISSING_INPUT
            cfo_minus_ni = (float(cfo) - float(ni_cont)) if (is_valid_num(ni_cont) and is_valid_num(cfo)) else np.nan

        # B. Cash Conversion = CFO / NI_continuing
        cash_conv, st_cc = safe_div(cfo, ni_cont, allow_negative_den=False)
        cc_note = "valid" if st_cc == STATUS_VALID else (
            "not_meaningful_non_positive_earnings" if st_cc == STATUS_INVALID_DENOMINATOR else "missing_input"
        )

        # C. Earnings vs CFO growth divergence
        if i > 0 and (fy - int(d.iloc[i - 1]["fiscal_year"]) == 1):
            prev = d.iloc[i - 1]
            ni_prev = prev.get("net_income_continuing")
            if not is_valid_num(ni_prev):
                ni_prev = prev.get("net_income")
            ni_g, _ = safe_growth(ni_cont, ni_prev)
            cfo_g, _ = safe_growth(cfo, prev.get("cfo"))
            div_g = (ni_g - cfo_g) if (is_valid_num(ni_g) and is_valid_num(cfo_g)) else np.nan
        else:
            ni_g, cfo_g, div_g = np.nan, np.nan, np.nan

        # D. Cumulative cash conversion
        if is_valid_num(cfo) and is_valid_num(ni_cont) and cum_valid:
            cum_cfo += float(cfo)
            cum_ni += float(ni_cont)
            cum_cc, _ = safe_div(cum_cfo, cum_ni, allow_negative_den=False)
        else:
            cum_valid = False
            cum_cc = np.nan

        # E. Positive accrual persistence
        if is_valid_num(acc_ratio) and float(acc_ratio) > HIGH_ACCRUAL_THRESHOLD:
            pos_streak += 1
        else:
            pos_streak = 0

        acc_sign = (
            "positive_accruals_ni_gt_cfo" if is_valid_num(acc_ratio) and acc_ratio > 0
            else ("negative_accruals_cfo_gt_ni" if is_valid_num(acc_ratio) and acc_ratio < 0 else "unavailable_or_zero")
        )

        rows.append({
            "fiscal_year": fy,
            "net_income_continuing": round(float(ni_cont), 2) if is_valid_num(ni_cont) else np.nan,
            "net_income_total": round(float(ni_tot), 2) if is_valid_num(ni_tot) else np.nan,
            "cfo": round(float(cfo), 2) if is_valid_num(cfo) else np.nan,
            "avg_total_assets": round(float(avg_ta), 2) if is_valid_num(avg_ta) else np.nan,
            "accrual_ratio": round(float(acc_ratio), 4) if is_valid_num(acc_ratio) else np.nan,
            "accrual_direction": acc_sign,
            "cash_conversion": round(float(cash_conv), 4) if is_valid_num(cash_conv) else np.nan,
            "cash_conversion_status": cc_note,
            "cfo_minus_ni": round(float(cfo_minus_ni), 2) if is_valid_num(cfo_minus_ni) else np.nan,
            "ni_growth": round(float(ni_g), 4) if is_valid_num(ni_g) else np.nan,
            "cfo_growth": round(float(cfo_g), 4) if is_valid_num(cfo_g) else np.nan,
            "earnings_cfo_growth_spread": round(float(div_g), 4) if is_valid_num(div_g) else np.nan,
            "cumulative_cash_conversion": round(float(cum_cc), 4) if is_valid_num(cum_cc) else np.nan,
            "high_accrual_streak_years": pos_streak,
            "data_quality_status": st_acc,
        })
    return pd.DataFrame(rows)
