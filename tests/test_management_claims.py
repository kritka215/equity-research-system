"""Unit tests for MD&A management claim extraction."""

import pandas as pd

from erp_core.text_intelligence.management_claims import extract_management_claims


def test_extract_management_claims_from_mda():
    corpus = pd.DataFrame(
        [
            {
                "paragraph_id": "p1",
                "doc_id": "d1",
                "ticker": "TEST",
                "sector": "Technology & Software",
                "form_type": "10-K",
                "filing_date": "2024-07-30",
                "period_end": "2024-06-30",
                "fiscal_year": 2024,
                "section_code": "Item 7",
                "text": (
                    "We expect operating margin expansion in fiscal 2025 driven by cloud scale. "
                    "We plan to increase capital expenditures to expand AI data center capacity."
                ),
            }
        ]
    )
    claims = extract_management_claims(corpus)
    assert len(claims) == 2
    assert set(claims["claim_type"]) == {"margin_expansion", "capex_investment"}
    assert all(claims["expected_direction"] == "up")
