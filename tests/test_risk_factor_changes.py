"""Unit tests for year-over-year risk factor diffing."""

import pandas as pd

from erp_core.text_intelligence.risk_factor_changes import compute_yoy_risk_changes


def test_yoy_risk_changes_detects_new_unchanged_and_removed():
    df = pd.DataFrame(
        [
            {
                "risk_id": "r_old_1",
                "doc_id": "d2023",
                "ticker": "TEST",
                "form_type": "10-K",
                "filing_date": "2024-02-01",
                "period_end": "2023-12-31",
                "fiscal_year": 2023,
                "risk_category": "cybersecurity_privacy",
                "risk_title": "Cybersecurity risk",
                "text": "Cybersecurity breaches and unauthorized network access could harm our reputation and operations.",
            },
            {
                "risk_id": "r_old_2",
                "doc_id": "d2023",
                "ticker": "TEST",
                "form_type": "10-K",
                "filing_date": "2024-02-01",
                "period_end": "2023-12-31",
                "fiscal_year": 2023,
                "risk_category": "labor_talent",
                "risk_title": "Labor risk",
                "text": "Unionization efforts at regional distribution warehouses could increase operating costs.",
            },
            {
                "risk_id": "r_new_1",
                "doc_id": "d2024",
                "ticker": "TEST",
                "form_type": "10-K",
                "filing_date": "2025-02-01",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "risk_category": "cybersecurity_privacy",
                "risk_title": "Cybersecurity risk",
                "text": "Cybersecurity breaches and unauthorized network access could harm our reputation and operations.",
            },
            {
                "risk_id": "r_new_2",
                "doc_id": "d2024",
                "ticker": "TEST",
                "form_type": "10-K",
                "filing_date": "2025-02-01",
                "period_end": "2024-12-31",
                "fiscal_year": 2024,
                "risk_category": "ai_technology_disruption",
                "risk_title": "AI disruption risk",
                "text": "Rapid adoption of generative artificial intelligence models requires massive GPU capital investment.",
            },
        ]
    )
    changes = compute_yoy_risk_changes(df, unchanged_threshold=0.85, modified_threshold=0.35)
    types = set(changes["change_type"])
    assert "unchanged" in types
    assert "new_risk" in types
    assert "removed_risk" in types
