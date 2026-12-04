"""Management claim extraction from SEC MD&A prose."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

from erp_core.text_intelligence.common import make_deterministic_id
from erp_core.text_intelligence.text_cleaning import split_sentences

_CLAIM_CUE_RE = re.compile(
    r"\b(?:expect(?:s|ed|ing)?|anticipate(?:s|d)?|believe(?:s|d)?|intend(?:s|ed)?|"
    r"continue(?:s|d)?\s+to|focus(?:ed|ing)?\s+on|positioned\s+to|committed\s+to|"
    r"plan(?:s|ning)?\s+to|will\s+(?:increase|expand|improve|invest|reduce|drive|grow|moderate|decline))\b",
    re.IGNORECASE,
)

_CLAIM_TYPE_RULES: list[tuple[str, re.Pattern[str]]] = [
    (
        "margin_expansion",
        re.compile(
            r"\b(?:gross\s+margin|operating\s+margin|margin\s+expansion|expand\s+margins?|"
            r"operating\s+leverage|profitability|margin\s+improvement)\b",
            re.I,
        ),
    ),
    (
        "capex_investment",
        re.compile(
            r"\b(?:capital\s+expenditures?|capex|data\s+center\s+capacity|infrastructure\s+investment|"
            r"manufacturing\s+capacity|property\s+and\s+equipment)\b",
            re.I,
        ),
    ),
    (
        "cost_efficiency",
        re.compile(
            r"\b(?:cost\s+reduction|cost\s+discipline|cost\s+structure|restructuring|"
            r"operating\s+expenses?|productivity|efficiency|streamline)\b",
            re.I,
        ),
    ),
    (
        "working_capital_inventory",
        re.compile(
            r"\b(?:inventory\s+levels?|inventories|working\s+capital|accounts\s+receivable|"
            r"cash\s+conversion|days\s+sales)\b",
            re.I,
        ),
    ),
    (
        "demand_outlook",
        re.compile(
            r"\b(?:customer\s+demand|strong\s+demand|order\s+backlog|remaining\s+performance\s+obligations|"
            r"bookings|pipeline|adoption)\b",
            re.I,
        ),
    ),
    (
        "revenue_growth",
        re.compile(
            r"\b(?:revenue\s+growth|grow\s+revenue|net\s+sales|top[- ]line|market\s+share\s+gains)\b",
            re.I,
        ),
    ),
]

_UP_RE = re.compile(
    r"\b(?:increase|expand|expansion|improve|improvement|grow|growth|accelerate|strong|higher|elevated|invest)\b",
    re.I,
)
_DOWN_RE = re.compile(
    r"\b(?:reduce|reduction|decrease|decline|lower|moderate|moderation|compress|compression|discipline|streamline|headwind)\b",
    re.I,
)


def _infer_expected_direction(claim_type: str, sentence: str) -> str:
    has_up = bool(_UP_RE.search(sentence))
    has_down = bool(_DOWN_RE.search(sentence))
    if claim_type == "cost_efficiency":
        return "down" if has_down else ("up" if has_up else "neutral")
    if has_up and not has_down:
        return "up"
    if has_down and not has_up:
        return "down"
    return "up" if has_up else ("down" if has_down else "neutral")


def extract_management_claims(corpus_df: pd.DataFrame) -> pd.DataFrame:
    """Extract structured strategic/forward-looking claims from MD&A paragraphs."""
    if corpus_df.empty:
        return pd.DataFrame()

    mda = corpus_df[corpus_df["section_code"].isin(["Item 7", "Part I Item 2"])]
    rows: list[dict[str, Any]] = []

    for _, p in mda.iterrows():
        for s_idx, sent in enumerate(split_sentences(str(p["text"]))):
            if not _CLAIM_CUE_RE.search(sent):
                continue
            matched_type = None
            for ctype, pat in _CLAIM_TYPE_RULES:
                if pat.search(sent):
                    matched_type = ctype
                    break
            if matched_type is None:
                continue

            direction = _infer_expected_direction(matched_type, sent)
            cid = make_deterministic_id(p["paragraph_id"], s_idx, matched_type)
            rows.append(
                {
                    "claim_id": cid,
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
                    "claim_type": matched_type,
                    "expected_direction": direction,
                    "claim_text": sent,
                }
            )

    return pd.DataFrame(rows)
