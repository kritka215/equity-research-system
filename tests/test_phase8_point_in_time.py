"""Point-in-time integrity tests for Phase 8."""

import pandas as pd

from erp_core.text_intelligence.claim_validation import validate_claims_against_outcomes


def test_claim_validation_never_looks_backward_or_same_period():
    claims = pd.DataFrame(
        [
            {
                "claim_id": "c_pit",
                "doc_id": "d_pit",
                "paragraph_id": "p_pit",
                "ticker": "PIT",
                "sector": "Industrials",
                "form_type": "10-K",
                "filing_date": "2025-02-15",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "section_code": "Item 7",
                "claim_type": "revenue_growth",
                "expected_direction": "up",
                "claim_text": "We expect revenue growth to continue in fiscal 2025.",
            }
        ]
    )
    # Only historical / same-period rows exist (no 2025-12-31)
    panel = pd.DataFrame(
        [
            {"ticker": "PIT", "period_end": "2023-12-31", "revenue": 900.0, "gross_profit": 300.0, "operating_income": 100.0, "capex": 40.0, "inventory": 80.0, "cfo": 120.0},
            {"ticker": "PIT", "period_end": "2024-12-31", "revenue": 1000.0, "gross_profit": 350.0, "operating_income": 120.0, "capex": 45.0, "inventory": 85.0, "cfo": 140.0},
        ]
    )
    out = validate_claims_against_outcomes(claims, panel)
    assert out.iloc[0]["validation_status"] == "pending_future_period"
    assert pd.isna(out.iloc[0]["outcome_period_end"])
