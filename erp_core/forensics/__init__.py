"""
Forensic Accounting & Financial Credibility Engine (Phase 7).

Company-agnostic analytical modules:
  - Beneish M-Score (8-variable)
  - Sloan Accrual Analysis
  - Piotroski F-Score (9-signal)
  - Altman Z-Score (Z, Z', Z'')
  - Financial Reality Checks (configurable rule-based diagnostics)
"""
from .common import (
    STATUS_VALID,
    STATUS_PARTIAL,
    STATUS_MISSING_INPUT,
    STATUS_NOT_APPLICABLE,
    STATUS_INVALID_DENOMINATOR,
    STATUS_REQUIRES_REVIEW,
    safe_div,
    safe_growth,
)
from .beneish import compute_beneish_panel
from .sloan import compute_sloan_panel
from .piotroski import compute_piotroski_panel
from .altman import compute_altman_panel
from .reality_checks import RealityCheckThresholds, run_reality_checks

__all__ = [
    "STATUS_VALID",
    "STATUS_PARTIAL",
    "STATUS_MISSING_INPUT",
    "STATUS_NOT_APPLICABLE",
    "STATUS_INVALID_DENOMINATOR",
    "STATUS_REQUIRES_REVIEW",
    "safe_div",
    "safe_growth",
    "compute_beneish_panel",
    "compute_sloan_panel",
    "compute_piotroski_panel",
    "compute_altman_panel",
    "RealityCheckThresholds",
    "run_reality_checks",
]
