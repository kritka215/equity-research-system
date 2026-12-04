"""Unit tests for Loughran-McDonald dictionary scoring and negation handling."""

import pytest

from erp_core.text_intelligence.loughran_mcdonald import LoughranMcDonaldScorer


def test_lm_scorer_loads_official_dictionary_and_scores_negation():
    scorer = LoughranMcDonaldScorer()
    assert len(scorer.categories["Negative"]) > 1000
    assert len(scorer.categories["Positive"]) > 200

    pos_scores = scorer.score_text("Strong profit growth and favorable market opportunity improved performance.")
    neg_scores = scorer.score_text("We did not achieve strong profit growth and face severe litigation losses.")

    assert pos_scores.positive_count > 0
    assert pos_scores.net_tone > neg_scores.net_tone
    assert neg_scores.negative_count > pos_scores.negative_count
    assert neg_scores.litigious_count >= 1
