"""Unit tests for Financial Reality Checks engine."""
from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.forensics.reality_checks import RealityCheckThresholds, run_reality_checks


def test_reality_checks_trigger_ar_inv_cash_dilution():
    df = pd.DataFrame([
        dict(fiscal_year=2023, revenue=1000.0, cost_of_revenue=600.0, gross_profit=400.0,
             operating_income=150.0, net_income_continuing=100.0, cfo=110.0,
             receivables=100.0, inventory=100.0, accounts_payable=80.0,
             total_assets=1000.0, goodwill=50.0, intangibles=50.0,
             short_term_debt=50.0, long_term_debt=100.0, interest_expense=10.0,
             sbc=20.0, shares_diluted=100.0, tax_expense=25.0, pretax_income=125.0),
        dict(fiscal_year=2024, revenue=1100.0, cost_of_revenue=620.0, gross_profit=480.0,
             operating_income=180.0, net_income_continuing=130.0, cfo=60.0,
             receivables=160.0, inventory=150.0, accounts_payable=80.0,
             total_assets=1350.0, goodwill=120.0, intangibles=80.0,
             short_term_debt=100.0, long_term_debt=200.0, interest_expense=80.0,
             sbc=80.0, shares_diluted=108.0, tax_expense=10.0, pretax_income=140.0),
    ])
    flags = run_reality_checks(df, ticker="SYNTH", thresholds=RealityCheckThresholds())
    triggered = set(flags["rule_id"])
    assert {"RC-A1", "RC-B1", "RC-C1", "RC-D1", "RC-F2", "RC-G1", "RC-H1", "RC-H2", "RC-I1"}.issubset(triggered)
