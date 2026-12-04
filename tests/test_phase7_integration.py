"""End-to-end Phase 7 integration, single-company runner, and frozen-phase protection tests."""
from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.forensics.build_company_forensics import run_single_company


def test_p7_outputs_and_reports_exist():
    fdir = ROOT / "data/processed/forensics"
    for rel in [
        "universe/raw_canonical_panel.csv",
        "universe/forensic_panel.csv",
        "components/beneish_scores.csv",
        "components/sloan_accruals.csv",
        "components/piotroski_scores.csv",
        "components/altman_scores.csv",
        "reality_checks/reality_check_flags.csv",
        "data_quality/sec_source_provenance.csv",
        "data_quality/universe_coverage_summary.csv",
        "reports/universe_forensic_report.md",
        "reports/company_MSFT.md",
        "reports/company_AAPL.md",
    ]:
        assert (fdir / rel).exists(), f"Missing forensic output: {rel}"


def test_p7_single_company_runner_isolated():
    rep = run_single_company("MSFT")
    assert rep.exists() and "MICROSOFT" in rep.read_text(encoding="utf-8").upper()


def test_p7_frozen_phases_1_to_6_intact():
    for rel in [
        "data/processed/nke/dcf_valuation_summary.csv",
        "data/processed/ads/valuation/dcf_summary.csv",
        "data/processed/msft/valuation/dcf_summary.csv",
        "data/processed/hindunilvr/valuation/dcf_summary.csv",
        "data/processed/jpm/valuation/residual_income_summary.csv",
    ]:
        assert (ROOT / rel).exists(), f"Missing frozen Phase 1-6 output: {rel}"
    ads_dcf = pd.read_csv(ROOT / "data/processed/ads/valuation/dcf_summary.csv")
    assert "PROVISIONAL" in str(ads_dcf["status"].iloc[0])
    hul_dcf = pd.read_csv(ROOT / "data/processed/hindunilvr/valuation/dcf_summary.csv")
    assert "PROVISIONAL" in str(hul_dcf["status"].iloc[0])
