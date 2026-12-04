"""
Formulation-Aware Altman Z-Score Engine (Z, Z', Z'').

Formulations:
  1. public_manufacturing (Z):
       Z = 1.2*X1 + 1.4*X2 + 3.3*X3 + 0.6*X4_mkt + 1.0*X5
       Thresholds: >2.99 Safe, 1.81-2.99 Grey, <1.81 Distress
  2. private_manufacturing (Z'):
       Z' = 0.717*X1 + 0.847*X2 + 3.107*X3 + 0.420*X4_book + 0.998*X5
       Thresholds: >2.90 Safe, 1.23-2.90 Grey, <1.23 Distress
  3. non_manufacturing (Z''):
       Z'' = 6.56*X1 + 3.26*X2 + 6.72*X3 + 1.05*X4_book
       Thresholds: >2.60 Safe, 1.10-2.60 Grey, <1.10 Distress
  4. bank / financial:
       Returns not_applicable (industrial Altman is invalid for banks).
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from .common import (
    STATUS_INVALID_DENOMINATOR,
    STATUS_MISSING_INPUT,
    STATUS_NOT_APPLICABLE,
    STATUS_VALID,
    is_valid_num,
    safe_div,
)


def compute_altman_row(row: pd.Series, company_type: str = "non_manufacturing") -> dict:
    fy = int(row["fiscal_year"])
    ctype = str(company_type).lower()
    if ctype in ("bank", "financial", "insurance"):
        return {
            "fiscal_year": fy, "formulation": "none",
            "x1": np.nan, "x2": np.nan, "x3": np.nan, "x4": np.nan, "x5": np.nan,
            "z_score": np.nan, "distress_zone": STATUS_NOT_APPLICABLE,
            "data_quality_status": STATUS_NOT_APPLICABLE,
        }

    ta = row.get("total_assets")
    tl = row.get("total_liabilities")
    ca, cl = row.get("current_assets"), row.get("current_liabilities")
    wc = (float(ca) - float(cl)) if (is_valid_num(ca) and is_valid_num(cl)) else np.nan
    re = row.get("retained_earnings")
    ebit = row.get("operating_income")
    rev = row.get("revenue")

    x1, st1 = safe_div(wc, ta, allow_negative_den=False)
    x2, st2 = safe_div(re, ta, allow_negative_den=False)
    x3, st3 = safe_div(ebit, ta, allow_negative_den=False)
    x5, st5 = safe_div(rev, ta, allow_negative_den=False)

    if ctype == "public_manufacturing":
        eq_val = row.get("market_cap")
        x4, st4 = safe_div(eq_val, tl, allow_negative_den=False)
        req = [x1, x2, x3, x4, x5]
        sts = [st1, st2, st3, st4, st5]
        if all(is_valid_num(v) for v in req):
            z = 1.2 * x1 + 1.4 * x2 + 3.3 * x3 + 0.6 * x4 + 1.0 * x5
            zone = "safe" if z > 2.99 else ("grey" if z >= 1.81 else "distress_screening_flag")
            dq = STATUS_VALID
        else:
            z, zone = np.nan, "insufficient_inputs"
            dq = STATUS_MISSING_INPUT if STATUS_MISSING_INPUT in sts else STATUS_INVALID_DENOMINATOR
        form_name = "Z_public_manufacturing"

    elif ctype == "private_manufacturing":
        eq_val = row.get("equity")
        x4, st4 = safe_div(eq_val, tl, allow_negative_den=False)
        req = [x1, x2, x3, x4, x5]
        sts = [st1, st2, st3, st4, st5]
        if all(is_valid_num(v) for v in req):
            z = 0.717 * x1 + 0.847 * x2 + 3.107 * x3 + 0.420 * x4 + 0.998 * x5
            zone = "safe" if z > 2.90 else ("grey" if z >= 1.23 else "distress_screening_flag")
            dq = STATUS_VALID
        else:
            z, zone = np.nan, "insufficient_inputs"
            dq = STATUS_MISSING_INPUT if STATUS_MISSING_INPUT in sts else STATUS_INVALID_DENOMINATOR
        form_name = "Z_prime_private_manufacturing"

    else:  # non_manufacturing (Z'')
        eq_val = row.get("equity")
        x4, st4 = safe_div(eq_val, tl, allow_negative_den=False)
        req = [x1, x2, x3, x4]
        sts = [st1, st2, st3, st4]
        if all(is_valid_num(v) for v in req):
            z = 6.56 * x1 + 3.26 * x2 + 6.72 * x3 + 1.05 * x4
            zone = "safe" if z > 2.60 else ("grey" if z >= 1.10 else "distress_screening_flag")
            dq = STATUS_VALID
        else:
            z, zone = np.nan, "insufficient_inputs"
            dq = STATUS_MISSING_INPUT if STATUS_MISSING_INPUT in sts else STATUS_INVALID_DENOMINATOR
        form_name = "Z_double_prime_non_manufacturing"

    return {
        "fiscal_year": fy,
        "formulation": form_name,
        "x1": round(x1, 4) if is_valid_num(x1) else np.nan,
        "x2": round(x2, 4) if is_valid_num(x2) else np.nan,
        "x3": round(x3, 4) if is_valid_num(x3) else np.nan,
        "x4": round(x4, 4) if is_valid_num(x4) else np.nan,
        "x5": round(x5, 4) if is_valid_num(x5) else np.nan,
        "z_score": round(z, 4) if is_valid_num(z) else np.nan,
        "distress_zone": zone,
        "data_quality_status": dq,
    }


def compute_altman_panel(df: pd.DataFrame, company_type: str = "non_manufacturing") -> pd.DataFrame:
    d = df.sort_values("fiscal_year").reset_index(drop=True)
    return pd.DataFrame([compute_altman_row(d.iloc[i], company_type=company_type) for i in range(len(d))])
