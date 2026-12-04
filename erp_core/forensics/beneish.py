"""
Eight-Variable Beneish M-Score Engine (company-agnostic).

Formula:
  M = -4.84 + 0.920*DSRI + 0.528*GMI + 0.404*AQI + 0.892*SGI
            + 0.115*DEPI - 0.172*SGAI + 4.679*TATA - 0.327*LVGI

Screening threshold: M > -1.78 indicates elevated earnings-manipulation risk
(statistical screening indicator only, never proof of manipulation).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import (
    STATUS_INVALID_DENOMINATOR,
    STATUS_MISSING_INPUT,
    STATUS_REQUIRES_REVIEW,
    STATUS_VALID,
    is_valid_num,
    safe_div,
)

BENEISH_THRESHOLD = -1.78
EXTREME_INDEX_BOUND = 5.0


def compute_beneish_row(curr: pd.Series, prev: pd.Series) -> dict:
    """Compute all 8 Beneish indices and M-Score for consecutive years (prev -> curr)."""
    fy_curr = int(curr["fiscal_year"])
    fy_prev = int(prev["fiscal_year"])
    if fy_curr - fy_prev != 1:
        return {
            "fiscal_year": fy_curr,
            "dsri": np.nan, "gmi": np.nan, "aqi": np.nan, "sgi": np.nan,
            "depi": np.nan, "sgai": np.nan, "tata": np.nan, "lvgi": np.nan,
            "m_score": np.nan,
            "screening_flag": "not_applicable_non_consecutive_fy",
            "extreme_ratio_flag": False,
            "data_quality_status": STATUS_MISSING_INPUT,
            "missing_or_invalid_components": "non_consecutive_fiscal_years",
        }

    bad_notes: list[str] = []

    # 1. DSRI = (AR_t / Rev_t) / (AR_{t-1} / Rev_{t-1})
    ar_rev_c, st1 = safe_div(curr.get("receivables"), curr.get("revenue"), allow_negative_den=False)
    ar_rev_p, st2 = safe_div(prev.get("receivables"), prev.get("revenue"), allow_negative_den=False)
    dsri, st_dsri = safe_div(ar_rev_c, ar_rev_p, allow_negative_den=False)
    if st1 != STATUS_VALID or st2 != STATUS_VALID or st_dsri != STATUS_VALID:
        eff_st = STATUS_INVALID_DENOMINATOR if STATUS_INVALID_DENOMINATOR in (st1, st2, st_dsri) else STATUS_MISSING_INPUT
        bad_notes.append(f"DSRI:{eff_st}")

    # 2. GMI = GM_{t-1} / GM_t
    gm_c, st_gmc = safe_div(curr.get("gross_profit"), curr.get("revenue"), allow_negative_den=False)
    gm_p, st_gmp = safe_div(prev.get("gross_profit"), prev.get("revenue"), allow_negative_den=False)
    gmi, st_gmi = safe_div(gm_p, gm_c, allow_negative_den=False)
    if st_gmc != STATUS_VALID or st_gmp != STATUS_VALID or st_gmi != STATUS_VALID:
        eff_st = STATUS_INVALID_DENOMINATOR if STATUS_INVALID_DENOMINATOR in (st_gmc, st_gmp, st_gmi) else STATUS_MISSING_INPUT
        bad_notes.append(f"GMI:{eff_st}")

    # 3. AQI = [1 - (CA_t + PPE_t) / TA_t] / [1 - (CA_{t-1} + PPE_{t-1}) / TA_{t-1}]
    def _non_current_other_share(row: pd.Series) -> tuple[float, str]:
        ca, ppe, ta = row.get("current_assets"), row.get("ppe_net"), row.get("total_assets")
        if not (is_valid_num(ca) and is_valid_num(ppe) and is_valid_num(ta)):
            return np.nan, STATUS_MISSING_INPUT
        if float(ta) <= 0.0:
            return np.nan, STATUS_INVALID_DENOMINATOR
        return 1.0 - (float(ca) + float(ppe)) / float(ta), STATUS_VALID

    nc_c, st_ncc = _non_current_other_share(curr)
    nc_p, st_ncp = _non_current_other_share(prev)
    aqi, st_aqi = safe_div(nc_c, nc_p, allow_negative_den=False)
    if st_aqi != STATUS_VALID:
        bad_notes.append(f"AQI:{st_aqi if st_ncc == STATUS_VALID and st_ncp == STATUS_VALID else st_ncc}")

    # 4. SGI = Rev_t / Rev_{t-1}
    sgi, st_sgi = safe_div(curr.get("revenue"), prev.get("revenue"), allow_negative_den=False)
    if st_sgi != STATUS_VALID:
        bad_notes.append(f"SGI:{st_sgi}")

    # 5. DEPI = [Dep_{t-1} / (PPE_{t-1} + Dep_{t-1})] / [Dep_t / (PPE_t + Dep_t)]
    def _dep_rate(row: pd.Series) -> tuple[float, str]:
        dep, ppe = row.get("da"), row.get("ppe_net")
        if not (is_valid_num(dep) and is_valid_num(ppe)):
            return np.nan, STATUS_MISSING_INPUT
        denom = float(ppe) + float(dep)
        if denom <= 0.0:
            return np.nan, STATUS_INVALID_DENOMINATOR
        return float(dep) / denom, STATUS_VALID

    dr_c, st_drc = _dep_rate(curr)
    dr_p, st_drp = _dep_rate(prev)
    depi, st_depi = safe_div(dr_p, dr_c, allow_negative_den=False)
    if st_depi != STATUS_VALID:
        bad_notes.append(f"DEPI:{st_depi}")

    # 6. SGAI = (SGA_t / Rev_t) / (SGA_{t-1} / Rev_{t-1})
    sga_c, st_sc = safe_div(curr.get("sga"), curr.get("revenue"), allow_negative_den=False)
    sga_p, st_sp = safe_div(prev.get("sga"), prev.get("revenue"), allow_negative_den=False)
    sgai, st_sgai = safe_div(sga_c, sga_p, allow_negative_den=False)
    if st_sc != STATUS_VALID or st_sp != STATUS_VALID or st_sgai != STATUS_VALID:
        eff_st = STATUS_INVALID_DENOMINATOR if STATUS_INVALID_DENOMINATOR in (st_sc, st_sp, st_sgai) else STATUS_MISSING_INPUT
        bad_notes.append(f"SGAI:{eff_st}")

    # 7. TATA = (NI_continuing_t - CFO_t) / TA_t
    ni_c = curr.get("net_income_continuing")
    if not is_valid_num(ni_c):
        ni_c = curr.get("net_income")
    cfo_c = curr.get("cfo")
    ta_c = curr.get("total_assets")
    if is_valid_num(ni_c) and is_valid_num(cfo_c):
        tata, st_tata = safe_div(float(ni_c) - float(cfo_c), ta_c, allow_negative_den=False)
    else:
        tata, st_tata = np.nan, STATUS_MISSING_INPUT
    if st_tata != STATUS_VALID:
        bad_notes.append(f"TATA:{st_tata}")

    # 8. LVGI = [(STD_t + LTD_t) / TA_t] / [(STD_{t-1} + LTD_{t-1}) / TA_{t-1}]
    def _lev(row: pd.Series) -> tuple[float, str]:
        std, ltd, ta = row.get("short_term_debt"), row.get("long_term_debt"), row.get("total_assets")
        if not (is_valid_num(std) and is_valid_num(ltd) and is_valid_num(ta)):
            return np.nan, STATUS_MISSING_INPUT
        if float(ta) <= 0.0:
            return np.nan, STATUS_INVALID_DENOMINATOR
        return (float(std) + float(ltd)) / float(ta), STATUS_VALID

    lev_c, st_lc = _lev(curr)
    lev_p, st_lp = _lev(prev)
    lvgi, st_lvgi = safe_div(lev_c, lev_p, allow_negative_den=False)
    if st_lvgi != STATUS_VALID:
        bad_notes.append(f"LVGI:{st_lvgi if st_lc == STATUS_VALID and st_lp == STATUS_VALID else st_lc}")

    indices = [dsri, gmi, aqi, sgi, depi, sgai, tata, lvgi]
    extreme_flag = any(is_valid_num(v) and abs(float(v)) > EXTREME_INDEX_BOUND for v in indices)

    if all(is_valid_num(v) for v in indices):
        m_score = (
            -4.84
            + 0.920 * dsri
            + 0.528 * gmi
            + 0.404 * aqi
            + 0.892 * sgi
            + 0.115 * depi
            - 0.172 * sgai
            + 4.679 * tata
            - 0.327 * lvgi
        )
        dq = STATUS_REQUIRES_REVIEW if extreme_flag else STATUS_VALID
        s_flag = "elevated_manipulation_risk_indicator" if m_score > BENEISH_THRESHOLD else "below_threshold"
    else:
        m_score = np.nan
        dq = STATUS_MISSING_INPUT if any("missing_input" in n for n in bad_notes) else STATUS_INVALID_DENOMINATOR
        s_flag = "insufficient_or_invalid_inputs"

    return {
        "fiscal_year": fy_curr,
        "dsri": round(dsri, 4) if is_valid_num(dsri) else np.nan,
        "gmi": round(gmi, 4) if is_valid_num(gmi) else np.nan,
        "aqi": round(aqi, 4) if is_valid_num(aqi) else np.nan,
        "sgi": round(sgi, 4) if is_valid_num(sgi) else np.nan,
        "depi": round(depi, 4) if is_valid_num(depi) else np.nan,
        "sgai": round(sgai, 4) if is_valid_num(sgai) else np.nan,
        "tata": round(tata, 4) if is_valid_num(tata) else np.nan,
        "lvgi": round(lvgi, 4) if is_valid_num(lvgi) else np.nan,
        "m_score": round(m_score, 4) if is_valid_num(m_score) else np.nan,
        "screening_flag": s_flag,
        "extreme_ratio_flag": extreme_flag,
        "data_quality_status": dq,
        "missing_or_invalid_components": "; ".join(bad_notes) if bad_notes else "none",
    }


def compute_beneish_panel(df: pd.DataFrame) -> pd.DataFrame:
    """Compute Beneish M-Score across sorted fiscal years of a single company DataFrame."""
    d = df.sort_values("fiscal_year").reset_index(drop=True)
    rows = []
    for i in range(1, len(d)):
        rows.append(compute_beneish_row(d.iloc[i], d.iloc[i - 1]))
    return pd.DataFrame(rows)
