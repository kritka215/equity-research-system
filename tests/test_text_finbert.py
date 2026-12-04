"""Unit tests for FinBERT adapter honesty when dependencies are unavailable."""

import math

from erp_core.text_intelligence.finbert import FinBertScorer


def test_finbert_marks_unavailable_never_fabricates():
    scorer = FinBertScorer(enabled=True)
    results = scorer.score_batch(["Revenue increased 10% year over year."])
    assert len(results) == 1
    if not scorer.is_available:
        assert scorer.status in {"unavailable_dependency", "unavailable_weights"}
        assert math.isnan(results[0].positive)
        assert math.isnan(results[0].negative)
        assert math.isnan(results[0].net_score)
        assert results[0].status == scorer.status
