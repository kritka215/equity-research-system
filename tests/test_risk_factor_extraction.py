"""Unit tests for Item 1A risk factor extraction and taxonomy classification."""

import pandas as pd

from erp_core.text_intelligence.risk_factor_extraction import extract_risk_factors


def test_extract_risk_factors_classifies_categories_and_severity():
    corpus = pd.DataFrame(
        [
            {
                "paragraph_id": "p1",
                "doc_id": "d1",
                "ticker": "TEST",
                "sector": "Semiconductors",
                "form_type": "10-K",
                "filing_date": "2025-02-20",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "section_code": "Item 1A",
                "paragraph_index": 0,
                "word_count": 20,
                "text": "Cybersecurity attacks, ransomware, and data breach incidents could materially and adversely affect our operations.",
            },
            {
                "paragraph_id": "p2",
                "doc_id": "d1",
                "ticker": "TEST",
                "sector": "Semiconductors",
                "form_type": "10-K",
                "filing_date": "2025-02-20",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "section_code": "Item 1A",
                "paragraph_index": 1,
                "word_count": 18,
                "text": "New export control restrictions and tariffs on semiconductor products may reduce international demand.",
            },
        ]
    )
    out = extract_risk_factors(corpus)
    assert len(out) == 2
    assert out.iloc[0]["risk_category"] == "cybersecurity_privacy"
    assert out.iloc[0]["severity_cue"] == "high"
    assert out.iloc[1]["risk_category"] == "geopolitical_trade"
