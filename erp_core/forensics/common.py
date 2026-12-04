"""
Common constants, data-quality statuses, and safe arithmetic helpers for forensics.

Never silently converts missing values (NaN/None) into zero, and explicitly
distinguishes missing inputs from invalid (zero/negative) denominators.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

STATUS_VALID = "valid"
STATUS_PARTIAL = "partial"
STATUS_MISSING_INPUT = "missing_input"
STATUS_NOT_APPLICABLE = "not_applicable"
STATUS_INVALID_DENOMINATOR = "invalid_denominator"
STATUS_REQUIRES_REVIEW = "requires_review"


def safe_div(
    num: float | int | None,
    den: float | int | None,
    *,
    allow_negative_den: bool = True,
) -> tuple[float, str]:
    """
    Safely divide num by den, returning (value, status).

    Returns (np.nan, STATUS_MISSING_INPUT) if either operand is missing,
    and (np.nan, STATUS_INVALID_DENOMINATOR) if den == 0 (or <= 0 when
    allow_negative_den=False).
    """
    if num is None or den is None:
        return np.nan, STATUS_MISSING_INPUT
    try:
        n = float(num)
        d = float(den)
    except (TypeError, ValueError):
        return np.nan, STATUS_MISSING_INPUT
    if np.isnan(n) or np.isnan(d):
        return np.nan, STATUS_MISSING_INPUT
    if d == 0.0 or (not allow_negative_den and d <= 0.0):
        return np.nan, STATUS_INVALID_DENOMINATOR
    return n / d, STATUS_VALID


def safe_growth(curr: float | None, prev: float | None) -> tuple[float, str]:
    """Compute (curr - prev) / abs(prev) when prev > 0; flags non-positive prior."""
    if curr is None or prev is None:
        return np.nan, STATUS_MISSING_INPUT
    c, p = float(curr), float(prev)
    if np.isnan(c) or np.isnan(p):
        return np.nan, STATUS_MISSING_INPUT
    if p <= 0.0:
        return np.nan, STATUS_INVALID_DENOMINATOR
    return (c - p) / p, STATUS_VALID


def is_valid_num(x: object) -> bool:
    if x is None:
        return False
    try:
        return not np.isnan(float(x))
    except (TypeError, ValueError):
        return False
