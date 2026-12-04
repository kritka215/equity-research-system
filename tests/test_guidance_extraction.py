"""Unit tests for Phase 8 guidance extraction."""

import pandas as pd

from erp_core.text_intelligence.guidance_extraction import extract_guidance_from_corpus


def test_extract_quantitative_and_qualitative_guidance():
    corpus = pd.DataFrame(
        [
            {
                "paragraph_id": "p1",
                "doc_id": "d1",
                "ticker": "TEST",
                "sector": "Technology & Software",
                "form_type": "10-K",
                "filing_date": "2025-02-01",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "section_code": "Item 7",
                "text": (
                    "For fiscal 2025, we expect revenue to be $10.0 billion to $12.0 billion. "
                    "We also expect capital expenditures of approximately $1.5 billion in fiscal 2025. "
                    "We anticipate gross margin will expand next fiscal year."
                ),
            }
        ]
    )
    out = extract_guidance_from_corpus(corpus, min_confidence=0.45)
    assert len(out) == 3

    rev = out[out["metric"] == "revenue"].iloc[0]
    assert rev["guidance_type"] == "quantitative_range"
    assert rev["low_value"] == 10000.0
    assert rev["high_value"] == 12000.0
    assert rev["midpoint_value"] == 11000.0
    assert rev["unit"] == "USD_M"
    assert rev["target_horizon"] == "FY2025"

    capex = out[out["metric"] == "capex"].iloc[0]
    assert capex["guidance_type"] == "quantitative_point"
    assert capex["midpoint_value"] == 1500.0

    gm = out[out["metric"] == "gross_margin"].iloc[0]
    assert gm["guidance_type"] == "qualitative"
    assert gm["direction"] == "up"
