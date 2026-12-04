"""Universe selection, provenance, point-in-time vintage, and bank-exclusion tests."""
from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))


def test_p7_universe_config_30_to_50_and_no_banks():
    cfg = yaml.safe_load((ROOT / "config/forensic_universe.yaml").read_text(encoding="utf-8"))
    comps = cfg["companies"]
    assert 30 <= len(comps) <= 50
    tickers = {c["ticker"] for c in comps}
    assert "JPM" not in tickers
    excl = {e["ticker"] for e in cfg["exclusions"]}
    assert "JPM" in excl


def test_p7_panel_coverage_provenance_and_pit_vintage():
    panel = pd.read_csv(ROOT / "data/processed/forensics/universe/forensic_panel.csv")
    assert panel["ticker"].nunique() >= 30
    assert len(panel) >= 200
    assert "JPM" not in set(panel["ticker"])

    prov = pd.read_csv(ROOT / "data/processed/forensics/data_quality/sec_source_provenance.csv")
    assert {"ticker", "cik", "fiscal_year", "filing_date", "accession_number", "xbrl_tag", "restated_flag"}.issubset(prov.columns)
    assert (prov["source"] == "SEC_EDGAR_CompanyFacts_PIT").all()
    assert panel.duplicated(subset=["ticker", "fiscal_year"]).sum() == 0


def test_p7_remediation_d7_01_cat_consolidated_cogs():
    raw = pd.read_csv(ROOT / "data/processed/forensics/universe/raw_canonical_panel.csv")
    cat25 = raw[(raw["ticker"] == "CAT") & (raw["fiscal_year"] == 2025)].iloc[0]
    assert abs(cat25["cost_of_revenue"] - 44752.0) < 1.0
    gm25 = cat25["gross_profit"] / cat25["revenue"]
    assert 0.25 < gm25 < 0.45
    rc = pd.read_csv(ROOT / "data/processed/forensics/reality_checks/reality_check_flags.csv")
    assert rc[(rc["ticker"] == "CAT") & (rc["fiscal_year"] == 2024)].empty


def test_p7_remediation_d7_02_altman_classifications():
    alt = pd.read_csv(ROOT / "data/processed/forensics/components/altman_scores.csv")
    for tk in ("AAPL", "CSCO", "NKE", "NVDA", "AMD", "QCOM", "AVGO"):
        forms = set(alt[alt["ticker"] == tk]["formulation"])
        assert forms == {"Z_double_prime_non_manufacturing"}
    for tk in ("INTC", "TSLA", "CAT"):
        forms = set(alt[alt["ticker"] == tk]["formulation"])
        assert forms == {"Z_public_manufacturing"}


def test_p7_remediation_d7_03_stock_split_market_cap():
    raw = pd.read_csv(ROOT / "data/processed/forensics/universe/raw_canonical_panel.csv")
    nvda21 = raw[(raw["ticker"] == "NVDA") & (raw["fiscal_year"] == 2021)].iloc[0]
    assert nvda21["cum_split_factor"] == 40.0
    assert nvda21["market_cap"] > 300000.0
    nvda22 = raw[(raw["ticker"] == "NVDA") & (raw["fiscal_year"] == 2022)].iloc[0]
    assert nvda22["cum_split_factor"] == 10.0
    assert nvda22["market_cap"] > 500000.0
    amzn21 = raw[(raw["ticker"] == "AMZN") & (raw["fiscal_year"] == 2021)].iloc[0]
    assert amzn21["cum_split_factor"] == 20.0
    assert amzn21["market_cap"] > 1500000.0


def test_p7_remediation_d7_04_and_d7_05_coverage():
    cov = pd.read_csv(ROOT / "data/processed/forensics/data_quality/universe_coverage_summary.csv").set_index("ticker")
    assert cov.loc["PEP", "valid_beneish_years"] >= 5
    assert cov.loc["WMT", "valid_beneish_years"] >= 6
    assert cov.loc["NKE", "valid_altman_years"] >= 7
    assert cov.loc["DE", "valid_altman_years"] == 0  # unclassified BS preserved as missing
    raw = pd.read_csv(ROOT / "data/processed/forensics/universe/raw_canonical_panel.csv")
    hd26 = raw[(raw["ticker"] == "HD") & (raw["fiscal_year"] == 2026)].iloc[0]
    assert hd26["inventory"] > 20000.0


def test_p7_surgical_derived_ebit_guards():
    import numpy as np
    from src.forensics.build_us_universe import derive_operating_income_safely

    # 1. Valid GP - SGA when R&D absent & non-energy (NKE)
    v, st = derive_operating_income_safely(
        {"gross_profit": 20000.0, "sga": 16000.0, "sector": "Consumer Discretionary & Retail"}
    )
    assert v == 4000.0 and st == "valid_derived_gp_sga"

    # 2. Blocked GP - SGA when R&D present (JNJ/MRK/PFE/HON)
    v_rd, st_rd = derive_operating_income_safely(
        {"gross_profit": 60000.0, "sga": 22000.0, "rd_expense": 15000.0, "sector": "Healthcare"}
    )
    assert np.isnan(v_rd) and st_rd == "requires_review_excluded_rd_or_upstream_opex"

    # 3. Blocked GP - SGA for Energy & Materials upstream COGS (CVX)
    v_en, st_en = derive_operating_income_safely(
        {"gross_profit": 80000.0, "sga": 9000.0, "sector": "Energy & Materials"}
    )
    assert np.isnan(v_en) and st_en == "requires_review_excluded_rd_or_upstream_opex"

    # 4. Valid Pretax + Int when OtherNonoperatingIncomeExpense absent (DE FY2025)
    v_pt, st_pt = derive_operating_income_safely(
        {"pretax_income": 9000.0, "interest_expense": 427.0, "sector": "Industrials"}
    )
    assert v_pt == 9427.0 and st_pt == "valid_derived_pretax_int"

    # 5. Blocked Pretax + Int when OtherNonoperatingIncomeExpense present (XOM)
    v_no, st_no = derive_operating_income_safely(
        {"pretax_income": 20000.0, "interest_expense": 800.0, "other_nonop_income": 3900.0, "sector": "Energy & Materials"}
    )
    assert np.isnan(v_no) and st_no == "requires_review_nonoperating_contamination"

    # 6. Verify actual panel statuses for JNJ, MRK, PFE, CVX, XOM, NKE, DE
    raw = pd.read_csv(ROOT / "data/processed/forensics/universe/raw_canonical_panel.csv")
    assert set(raw[raw["ticker"] == "NKE"]["operating_income_status"]) == {"valid_derived_gp_sga"}
    assert set(raw[raw["ticker"] == "JNJ"]["operating_income_status"]) == {"requires_review_excluded_rd_or_upstream_opex"}
    assert set(raw[raw["ticker"] == "XOM"]["operating_income_status"]) == {"requires_review_nonoperating_contamination"}
    de25 = raw[(raw["ticker"] == "DE") & (raw["fiscal_year"] == 2025)].iloc[0]
    assert de25["operating_income_status"] == "valid_derived_pretax_int"
