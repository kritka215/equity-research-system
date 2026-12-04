"""Unit tests for Phase 8 guidance revision timeline."""

import pandas as pd

from erp_core.text_intelligence.guidance_timeline import build_guidance_timeline


def test_guidance_revision_classification():
    df = pd.DataFrame(
        [
            {
                "guidance_id": "g1",
                "ticker": "TEST",
                "metric": "revenue",
                "target_horizon": "FY2025",
                "unit": "USD_M",
                "filing_date": "2025-02-01",
                "period_end": "2024-12-31",
                "low_value": 1000.0,
                "high_value": 1200.0,
                "midpoint_value": 1100.0,
            },
            {
                "guidance_id": "g2",
                "ticker": "TEST",
                "metric": "revenue",
                "target_horizon": "FY2025",
                "unit": "USD_M",
                "filing_date": "2025-05-01",
                "period_end": "2025-03-31",
                "low_value": 1150.0,
                "high_value": 1250.0,
                "midpoint_value": 1200.0,
            },
            {
                "guidance_id": "g3",
                "ticker": "TEST",
                "metric": "revenue",
                "target_horizon": "FY2025",
                "unit": "USD_M",
                "filing_date": "2025-08-01",
                "period_end": "2025-06-30",
                "low_value": 1175.0,
                "high_value": 1225.0,
                "midpoint_value": 1200.0,
            },
        ]
    )
    out = build_guidance_timeline(df)
    assert out["revision_status"].tolist() == ["initiated", "raised", "narrowed"]
    assert out["midpoint_delta"].iloc[1] == 100.0
