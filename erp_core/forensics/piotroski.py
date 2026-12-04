"""
Standard Nine-Signal Piotroski F-Score Engine (company-agnostic).

Signals (1 = pass, 0 = fail, NaN = missing/invalid input — never silent zero):
  Profitability:
    F1: ROA_t > 0 (NI_cont_t / Avg_TA_t)
    F2: CFO_t > 0
    F3: ROA_t > ROA_{t-1}
    F4: CFO_t > NI_cont_t
  Leverage, Liquidity & Funding:
    F5: LT_Debt_t / Avg_TA_t < LT_Debt_{t-1} / Avg_TA_{t-1} (or <= when both 0)
    F6: Current_Ratio_t > Current_Ratio_{t-1}
    F7: No new equity issuance (Shares_t <= Shares_{t-1}; basic or diluted)
  Operating Efficiency:
    F8: Gross_Margin_t > Gross_Margin_{t-1}
    F9: Asset_Turnover_t > Asset_Turnover_{t-1} (Rev_t / Avg_TA_t)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import (
    STATUS_MISSING_INPUT,
    STATUS_PARTIAL,
    STATUS_VALID,
    is_valid_num,
    safe_div,
)


def _ni_cont(row: pd.Series) -> float | None:
    v = row.get("net_income_continuing")
    return v if is_valid_num(v) else row.get("net_income")


def _shares(row: pd.Series) -> float | None:
    v = row.get("shares_basic")
    if is_valid_num(v):
        return v
    return row.get("shares_diluted")


def compute_piotroski_panel(df: pd.DataFrame) -> pd.DataFrame:
    d = df.sort_values("fiscal_year").reset_index(drop=True)
    # Precompute average total assets where consecutive years exist
    avg_tas: list[float] = []
    for i in range(len(d)):
        ta = d.iloc[i].get("total_assets")
        if i > 0 and (int(d.iloc[i]["fiscal_year"]) - int(d.iloc[i - 1]["fiscal_year"]) == 1):
            ta_p = d.iloc[i - 1].get("total_assets")
            avg_tas.append((float(ta) + float(ta_p)) / 2.0 if (is_valid_num(ta) and is_valid_num(ta_p)) else np.nan)
        else:
            avg_tas.append(np.nan)

    rows = []
    for i in range(1, len(d)):
        curr = d.iloc[i]
        prev = d.iloc[i - 1]
        fy = int(curr["fiscal_year"])
        if fy - int(prev["fiscal_year"]) != 1:
            rows.append({
                "fiscal_year": fy,
                **{f"f{k}": np.nan for k in range(1, 10)},
                "f_score_total": np.nan, "f_score_partial": 0, "signals_available": 0,
                "data_quality_status": STATUS_MISSING_INPUT,
            })
            continue

        avg_ta_c = avg_tas[i]
        avg_ta_p = avg_tas[i - 1] if is_valid_num(avg_tas[i - 1]) else prev.get("total_assets")

        ni_c, ni_p = _ni_cont(curr), _ni_cont(prev)
        cfo_c = curr.get("cfo")

        roa_c, _ = safe_div(ni_c, avg_ta_c, allow_negative_den=False)
        roa_p, _ = safe_div(ni_p, avg_ta_p, allow_negative_den=False)

        f1 = (1.0 if roa_c > 0.0 else 0.0) if is_valid_num(roa_c) else np.nan
        f2 = (1.0 if float(cfo_c) > 0.0 else 0.0) if is_valid_num(cfo_c) else np.nan
        f3 = (1.0 if roa_c > roa_p else 0.0) if (is_valid_num(roa_c) and is_valid_num(roa_p)) else np.nan
        f4 = (1.0 if float(cfo_c) > float(ni_c) else 0.0) if (is_valid_num(cfo_c) and is_valid_num(ni_c)) else np.nan

        lev_c, _ = safe_div(curr.get("long_term_debt"), avg_ta_c, allow_negative_den=False)
        lev_p, _ = safe_div(prev.get("long_term_debt"), avg_ta_p, allow_negative_den=False)
        if is_valid_num(lev_c) and is_valid_num(lev_p):
            f5 = 1.0 if (lev_c < lev_p or (lev_c == 0.0 and lev_p == 0.0)) else 0.0
        else:
            f5 = np.nan

        cr_c, _ = safe_div(curr.get("current_assets"), curr.get("current_liabilities"), allow_negative_den=False)
        cr_p, _ = safe_div(prev.get("current_assets"), prev.get("current_liabilities"), allow_negative_den=False)
        f6 = (1.0 if cr_c > cr_p else 0.0) if (is_valid_num(cr_c) and is_valid_num(cr_p)) else np.nan

        sh_c, sh_p = _shares(curr), _shares(prev)
        f7 = (1.0 if float(sh_c) <= float(sh_p) else 0.0) if (is_valid_num(sh_c) and is_valid_num(sh_p)) else np.nan

        gm_c, _ = safe_div(curr.get("gross_profit"), curr.get("revenue"), allow_negative_den=False)
        gm_p, _ = safe_div(prev.get("gross_profit"), prev.get("revenue"), allow_negative_den=False)
        f8 = (1.0 if gm_c > gm_p else 0.0) if (is_valid_num(gm_c) and is_valid_num(gm_p)) else np.nan

        at_c, _ = safe_div(curr.get("revenue"), avg_ta_c, allow_negative_den=False)
        at_p, _ = safe_div(prev.get("revenue"), avg_ta_p, allow_negative_den=False)
        f9 = (1.0 if at_c > at_p else 0.0) if (is_valid_num(at_c) and is_valid_num(at_p)) else np.nan

        sigs = [f1, f2, f3, f4, f5, f6, f7, f8, f9]
        avail = sum(1 for s in sigs if is_valid_num(s))
        partial_sum = int(sum(s for s in sigs if is_valid_num(s)))
        total_score = float(partial_sum) if avail == 9 else np.nan
        dq = STATUS_VALID if avail == 9 else (STATUS_PARTIAL if avail > 0 else STATUS_MISSING_INPUT)

        rows.append({
            "fiscal_year": fy,
            "roa": round(roa_c, 4) if is_valid_num(roa_c) else np.nan,
            "current_ratio": round(cr_c, 4) if is_valid_num(cr_c) else np.nan,
            "gross_margin": round(gm_c, 4) if is_valid_num(gm_c) else np.nan,
            "asset_turnover": round(at_c, 4) if is_valid_num(at_c) else np.nan,
            "f1_roa_pos": f1, "f2_cfo_pos": f2, "f3_roa_delta": f3, "f4_cfo_gt_ni": f4,
            "f5_lev_lower": f5, "f6_cr_higher": f6, "f7_no_dilution": f7,
            "f8_gm_higher": f8, "f9_at_higher": f9,
            "f_score_total": total_score,
            "f_score_partial": partial_sum,
            "signals_available": avail,
            "data_quality_status": dq,
        })
    return pd.DataFrame(rows)
