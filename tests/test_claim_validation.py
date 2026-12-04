"""Unit tests for Phase 8 management claim outcome validation."""

import pandas as pd

from erp_core.text_intelligence.claim_validation import validate_claims_against_outcomes


def test_claim_validation_confirmed_contradicted_and_pending():
    claims = pd.DataFrame(
        [
            {
                "claim_id": "c1",
                "doc_id": "d1",
                "paragraph_id": "p1",
                "ticker": "TEST",
                "sector": "Tech",
                "form_type": "10-K",
                "filing_date": "2024-02-01",
                "period_end": "2023-12-31",
                "fiscal_year": 2023,
                "section_code": "Item 7",
                "claim_type": "margin_expansion",
                "expected_direction": "up",
                "claim_text": "We expect operating margin to expand in 2024.",
            },
            {
                "claim_id": "c2",
                "doc_id": "d1",
                "paragraph_id": "p2",
                "ticker": "TEST",
                "sector": "Tech",
                "form_type": "10-K",
                "filing_date": "2024-02-01",
                "period_end": "2023-12-31",
                "fiscal_year": 2023,
                "section_code": "Item 7",
                "claim_type": "revenue_growth",
                "expected_direction": "up",
                "claim_text": "We expect revenue growth to accelerate in 2024.",
            },
            {
                "claim_id": "c3",
                "doc_id": "d2",
                "paragraph_id": "p3",
                "ticker": "TEST",
                "sector": "Tech",
                "form_type": "10-K",
                "filing_date": "2025-02-01",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "section_code": "Item 7",
                "claim_type": "capex_investment",
                "expected_direction": "up",
                "claim_text": "We expect capital expenditures to increase in 2025.",
            },
        ]
    )
    panel = pd.DataFrame(
        [
            {
                "ticker": "TEST",
                "period_end": "2023-12-31",
                "revenue": 1000.0,
                "gross_profit": 500.0,
                "operating_income": 200.0,
                "capex": 100.0,
                "inventory": 50.0,
                "cfo": 250.0,
            },
            {
                "ticker": "TEST",
                "period_end": "2024-12-31",
                "revenue": 900.0,
                "gross_profit": 460.0,
                "operating_income": 225.0,
                "capex": 120.0,
                "inventory": 45.0,
                "cfo": 260.0,
            },
        ]
    )
    out = validate_claims_against_outcomes(claims, panel)
    statuses = dict(zip(out["claim_id"], out["validation_status"]))
    assert statuses["c1"] == "supported"       # operating margin rose 20% -> 25%
    assert statuses["c2"] == "contradicted"    # revenue fell 1000 -> 900
    assert statuses["c3"] == "pending_future_period"


def test_10q_claim_vs_annual_panel_flagged_requires_review():
    claims = pd.DataFrame(
        [
            {
                "claim_id": "c_q3",
                "doc_id": "d_q3",
                "paragraph_id": "p_q3",
                "ticker": "TEST",
                "sector": "Tech",
                "form_type": "10-Q",
                "filing_date": "2024-11-01",
                "period_end": "2024-09-30",
                "fiscal_year": 2024,
                "section_code": "Part I Item 2",
                "claim_type": "capex_investment",
                "expected_direction": "up",
                "claim_text": "We expect capital expenditures to increase in the fourth quarter.",
            }
        ]
    )
    panel = pd.DataFrame(
        [
            {"ticker": "TEST", "period_end": "2023-12-31", "revenue": 1000.0, "gross_profit": 500.0, "operating_income": 200.0, "capex": 100.0, "inventory": 50.0, "cfo": 250.0},
            {"ticker": "TEST", "period_end": "2024-12-31", "revenue": 1100.0, "gross_profit": 560.0, "operating_income": 230.0, "capex": 150.0, "inventory": 52.0, "cfo": 270.0},
        ]
    )
    out = validate_claims_against_outcomes(claims, panel)
    assert out.iloc[0]["validation_status"] == "requires_review"
    assert bool(out.iloc[0]["period_comparable"]) is False
