"""Item 1A Risk Factor extraction, grouping, and taxonomy classification."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from erp_core.text_intelligence.common import make_deterministic_id

_RISK_CATEGORY_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "ai_technology_disruption",
        re.compile(
            r"\b(?:artificial\s+intelligence|generative\s+ai|\bai\b|machine\s+learning|"
            r"cloud\s+infrastructure|software\s+defects|technological\s+change|obsolescence)\b",
            re.I,
        ),
    ),
    (
        "cybersecurity_privacy",
        re.compile(
            r"\b(?:cybersecurity|cyber\s+attack|ransomware|data\s+breach|unauthorized\s+access|"
            r"data\s+privacy|gdpr|information\s+security|network\s+security)\b",
            re.I,
        ),
    ),
    (
        "supply_chain_manufacturing",
        re.compile(
            r"\b(?:supply\s+chain|semiconductor\s+shortage|foundry|contract\s+manufacturer|"
            r"raw\s+materials?|logistics|inventory|component\s+shortages?|manufacturing)\b",
            re.I,
        ),
    ),
    (
        "geopolitical_trade",
        re.compile(
            r"\b(?:tariff|export\s+control|geopolitical|sanctions|china|taiwan|russia|ukraine|"
            r"trade\s+restrictions|foreign\s+currency|exchange\s+rate)\b",
            re.I,
        ),
    ),
    (
        "regulatory_legal",
        re.compile(
            r"\b(?:antitrust|litigation|lawsuit|regulatory|fda|sec\s+enforcement|compliance|"
            r"intellectual\s+property|patent\s+infringement|environmental\s+laws?|climate\s+regulation)\b",
            re.I,
        ),
    ),
    (
        "macroeconomic_rates",
        re.compile(
            r"\b(?:macroeconomic|inflation|interest\s+rates?|recession|economic\s+downturn|"
            r"consumer\s+spending|credit\s+markets|unemployment)\b",
            re.I,
        ),
    ),
    (
        "competition_pricing",
        re.compile(
            r"\b(?:intense\s+competition|competitive\s+pressures?|price\s+competition|market\s+share|"
            r"new\s+entrants|pricing\s+pressure|margin\s+compression)\b",
            re.I,
        ),
    ),
    (
        "customer_concentration",
        re.compile(
            r"\b(?:customer\s+concentration|key\s+customers?|single\s+customer|distributor|"
            r"loss\s+of\s+a\s+major\s+customer)\b",
            re.I,
        ),
    ),
    (
        "labor_talent",
        re.compile(
            r"\b(?:attract\s+and\s+retain|skilled\s+personnel|labor\s+shortage|union|workforce|"
            r"key\s+executives?|talent)\b",
            re.I,
        ),
    ),
    (
        "financial_leverage_liquidity",
        re.compile(
            r"\b(?:indebtedness|debt\s+obligations|credit\s+rating|liquidity|covenants|"
            r"refinancing|capital\s+requirements|goodwill\s+impairment)\b",
            re.I,
        ),
    ),
]

_HIGH_SEVERITY_CUES = re.compile(
    r"\b(?:materially\s+and\s+adversely|severe|significant\s+adverse|catastrophic|substantial\s+losses)\b",
    re.I,
)


def classify_risk_category(text: str) -> str:
    """Assign primary thematic risk category based on domain keyword density."""
    best_cat = "general_operational"
    best_hits = 0
    for cat, pat in _RISK_CATEGORY_RULES:
        hits = len(pat.findall(text))
        if hits > best_hits:
            best_hits = hits
            best_cat = cat
    return best_cat


def extract_risk_title(text: str) -> str:
    """Extract a concise risk heading/summary from the opening clause of a risk paragraph."""
    first_sent = re.split(r"(?<=[\.\?\!])\s+", text.strip(), maxsplit=1)[0]
    if len(first_sent) <= 180:
        return first_sent
    return first_sent[:177].rstrip() + "..."


def extract_risk_factors(corpus_df: pd.DataFrame) -> pd.DataFrame:
    """Build structured Item 1A / Part II Item 1A risk factor database."""
    if corpus_df.empty:
        return pd.DataFrame()

    risk_secs = corpus_df[corpus_df["section_code"].isin(["Item 1A", "Part II Item 1A"])].copy()
    if risk_secs.empty:
        return pd.DataFrame()

    rows: list[dict[str, Any]] = []
    for _, p in risk_secs.iterrows():
        text = str(p["text"])
        cat = classify_risk_category(text)
        title = extract_risk_title(text)
        severity = "high" if _HIGH_SEVERITY_CUES.search(text) else "standard"
        rid = make_deterministic_id(p["doc_id"], p["section_code"], p["paragraph_index"])
        rows.append(
            {
                "risk_id": rid,
                "doc_id": p["doc_id"],
                "paragraph_id": p["paragraph_id"],
                "accession_number": p.get("accession_number"),
                "ticker": p["ticker"],
                "sector": p["sector"],
                "form_type": p["form_type"],
                "filing_date": p["filing_date"],
                "period_end": p["period_end"],
                "fiscal_year": p["fiscal_year"],
                "section_code": p["section_code"],
                "paragraph_index": int(p["paragraph_index"]),
                "risk_category": cat,
                "severity_cue": severity,
                "risk_title": title,
                "word_count": int(p["word_count"]),
                "text": text,
            }
        )

    return pd.DataFrame(rows)
