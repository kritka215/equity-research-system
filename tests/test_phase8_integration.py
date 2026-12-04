"""End-to-end integration test for Phase 8 analytical pipeline on synthetic corpus."""

import pandas as pd

from erp_core.text_intelligence.claim_validation import validate_claims_against_outcomes
from erp_core.text_intelligence.filing_parser import parse_filing_sections
from erp_core.text_intelligence.finbert import FinBertScorer
from erp_core.text_intelligence.guidance_extraction import extract_guidance_from_corpus
from erp_core.text_intelligence.guidance_timeline import build_guidance_timeline
from erp_core.text_intelligence.loughran_mcdonald import LoughranMcDonaldScorer
from erp_core.text_intelligence.management_claims import extract_management_claims
from erp_core.text_intelligence.risk_factor_extraction import extract_risk_factors
from erp_core.text_intelligence.sentiment import build_sentiment_timeline, score_corpus_sentiment


def test_phase8_pipeline_integration():
    raw_10k = (
        "\nItem 1. Business\n\n"
        + "We provide enterprise cloud software and analytics services to global customers. " * 10
        + "\nItem 1A. Risk Factors\n\n"
        + "Cybersecurity incidents and data breaches could materially and adversely impact customer trust. " * 10
        + "\nItem 7. Management's Discussion and Analysis\n\n"
        + "For fiscal 2025, we expect revenue to be $5.0 billion to $5.5 billion and expect operating margin expansion. " * 8
        + "\nItem 8. Financial Statements\nBalance sheet."
    )
    sections = parse_filing_sections(raw_10k, form_type="10-K", is_html=False)
    assert len(sections) >= 3

    rows = []
    for sec in sections:
        for idx, para in enumerate(sec.paragraphs):
            rows.append(
                {
                    "paragraph_id": f"doc1_{sec.section_code}_{idx}",
                    "doc_id": "doc1",
                    "ticker": "SYNTH",
                    "sector": "Technology & Software",
                    "form_type": "10-K",
                    "accession_number": "0000000000-24-000001",
                    "filing_date": "2024-08-01",
                    "period_end": "2024-06-30",
                    "fiscal_year": 2024,
                    "section_code": sec.section_code,
                    "section_name": sec.section_name,
                    "paragraph_index": idx,
                    "text": para,
                    "word_count": len(para.split()),
                    "char_count": len(para),
                }
            )
    corpus = pd.DataFrame(rows)

    lm = LoughranMcDonaldScorer()
    fb = FinBertScorer(enabled=False)
    sent = score_corpus_sentiment(corpus, lm, fb)
    sent_tl = build_sentiment_timeline(sent)
    guid = build_guidance_timeline(extract_guidance_from_corpus(corpus))
    risks = extract_risk_factors(corpus)
    claims = extract_management_claims(corpus)
    panel = pd.DataFrame(
        [
            {"ticker": "SYNTH", "period_end": "2024-06-30", "revenue": 4500.0, "gross_profit": 3000.0, "operating_income": 1000.0, "capex": 400.0, "inventory": 50.0, "cfo": 1200.0},
            {"ticker": "SYNTH", "period_end": "2025-06-30", "revenue": 5250.0, "gross_profit": 3600.0, "operating_income": 1350.0, "capex": 500.0, "inventory": 55.0, "cfo": 1500.0},
        ]
    )
    val = validate_claims_against_outcomes(claims, panel)

    assert not sent_tl.empty
    assert not guid.empty
    assert not risks.empty
    assert not val.empty
    assert (val["validation_status"] == "supported").any()
