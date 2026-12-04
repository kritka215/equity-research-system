"""Management guidance extraction from SEC MD&A and Business prose."""

from __future__ import annotations

from dataclasses import dataclass
import re
from typing import Any

import pandas as pd

from erp_core.text_intelligence.common import make_deterministic_id
from erp_core.text_intelligence.text_cleaning import split_sentences

_FORWARD_CUE_RE = re.compile(
    r"\b(?:expect(?:s|ed|ing)?|anticipate(?:s|d)?|project(?:s|ed|ing)?|forecast(?:s|ed|ing)?|"
    r"outlook|guidance|target(?:s|ed|ing)?|estimate(?:s|d)?|intend(?:s|ed)?|"
    r"capital\s+expenditures?\s+(?:are|is|will\s+be)\s+(?:expected|projected|estimated)|"
    r"for\s+fiscal\s+20\d{2}|in\s+fiscal\s+20\d{2}|next\s+fiscal\s+year|full\s+year\s+20\d{2})\b",
    re.IGNORECASE,
)

_METRIC_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("capex", re.compile(r"\b(?:capital\s+expenditures?|capex|additions\s+to\s+property)\b", re.I)),
    ("gross_margin", re.compile(r"\bgross\s+(?:profit\s+)?margin\b", re.I)),
    ("operating_margin", re.compile(r"\boperating\s+(?:income\s+)?margin\b", re.I)),
    ("operating_income", re.compile(r"\boperating\s+(?:income|profit|earnings)\b", re.I)),
    ("free_cash_flow", re.compile(r"\bfree\s+cash\s+flow\b", re.I)),
    ("eps", re.compile(r"\b(?:diluted\s+)?earnings\s+per\s+share|eps\b", re.I)),
    ("tax_rate", re.compile(r"\beffective\s+tax\s+rate|income\s+tax\s+rate\b", re.I)),
    ("revenue", re.compile(r"\b(?:total\s+)?(?:revenue|net\s+sales|revenues|sales)\b", re.I)),
]

_RANGE_DOLLAR_RE = re.compile(
    r"\$\s*(\d+(?:\.\d+)?)\s*(billion|million|thousand)?\s*(?:to|and|-|–)\s*\$?\s*(\d+(?:\.\d+)?)\s*(billion|million|thousand)?",
    re.I,
)
_SINGLE_DOLLAR_RE = re.compile(
    r"(?:(at\s+least|exceed|more\s+than|up\s+to|approximately|about|around|nearly)\s+)?\$\s*(\d+(?:\.\d+)?)\s*(billion|million|thousand)?",
    re.I,
)
_RANGE_PCT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*%?\s*(?:to|and|-|–)\s*(\d+(?:\.\d+)?)\s*%", re.I)
_SINGLE_PCT_RE = re.compile(
    r"(?:(at\s+least|exceed|more\s+than|up\s+to|approximately|about|around|nearly)\s+)?(\d+(?:\.\d+)?)\s*%",
    re.I,
)
_HORIZON_RE = re.compile(
    r"\b(FY\s*20\d{2}|fiscal\s+(?:year\s+)?20\d{2}|Q[1-4]\s*20\d{2}|20\d{2}|next\s+fiscal\s+year|full\s+year)\b",
    re.I,
)
_UP_RE = re.compile(r"\b(?:increase|grow|growth|higher|expand|improve|accelerate|stronger)\b", re.I)
_DOWN_RE = re.compile(r"\b(?:decrease|decline|lower|reduce|compress|moderate|soften|headwind)\b", re.I)
_FLAT_RE = re.compile(r"\b(?:flat|consistent|unchanged|stable|similar)\b", re.I)


def _scale_to_millions(val: float, unit_word: str | None) -> tuple[float, str]:
    u = (unit_word or "").lower()
    if u == "billion":
        return val * 1000.0, "USD_M"
    if u == "million":
        return val, "USD_M"
    if u == "thousand":
        return val / 1000.0, "USD_M"
    return val, "USD"


def _parse_numeric_guidance(sentence: str, metric: str) -> dict[str, Any]:
    """Extract numeric range or point estimate from a guidance sentence."""
    m = _RANGE_DOLLAR_RE.search(sentence)
    if m:
        u1 = m.group(2) or m.group(4)
        u2 = m.group(4) or m.group(2)
        v1, unit1 = _scale_to_millions(float(m.group(1)), u1)
        v2, unit2 = _scale_to_millions(float(m.group(3)), u2)
        low, high = min(v1, v2), max(v1, v2)
        unit = "USD_per_share" if metric == "eps" and unit1 == "USD" else unit2
        return {
            "guidance_type": "quantitative_range",
            "low_value": low,
            "high_value": high,
            "midpoint_value": (low + high) / 2.0,
            "unit": unit,
            "qualifier": "range",
        }

    m = _RANGE_PCT_RE.search(sentence)
    if m:
        v1, v2 = float(m.group(1)), float(m.group(2))
        low, high = min(v1, v2), max(v1, v2)
        return {
            "guidance_type": "quantitative_range",
            "low_value": low,
            "high_value": high,
            "midpoint_value": (low + high) / 2.0,
            "unit": "percent",
            "qualifier": "range",
        }

    m = _SINGLE_DOLLAR_RE.search(sentence)
    if m:
        qual_raw = (m.group(1) or "").lower()
        val, unit = _scale_to_millions(float(m.group(2)), m.group(3))
        if metric == "eps" and unit == "USD":
            unit = "USD_per_share"
        qual = "floor" if any(k in qual_raw for k in ("at least", "exceed", "more than")) else (
            "ceiling" if "up to" in qual_raw else "point"
        )
        return {
            "guidance_type": "quantitative_point",
            "low_value": val,
            "high_value": val,
            "midpoint_value": val,
            "unit": unit,
            "qualifier": qual,
        }

    m = _SINGLE_PCT_RE.search(sentence)
    if m:
        qual_raw = (m.group(1) or "").lower()
        val = float(m.group(2))
        qual = "floor" if any(k in qual_raw for k in ("at least", "exceed", "more than")) else (
            "ceiling" if "up to" in qual_raw else "point"
        )
        return {
            "guidance_type": "quantitative_point",
            "low_value": val,
            "high_value": val,
            "midpoint_value": val,
            "unit": "percent",
            "qualifier": qual,
        }

    return {
        "guidance_type": "qualitative",
        "low_value": float("nan"),
        "high_value": float("nan"),
        "midpoint_value": float("nan"),
        "unit": "qualitative",
        "qualifier": "qualitative",
    }


def _infer_direction(sentence: str) -> str:
    if _UP_RE.search(sentence):
        return "up"
    if _DOWN_RE.search(sentence):
        return "down"
    if _FLAT_RE.search(sentence):
        return "flat"
    return "neutral"


def _normalize_horizon(sentence: str) -> str:
    m = _HORIZON_RE.search(sentence)
    if not m:
        return "unspecified"
    raw = re.sub(r"\s+", " ", m.group(1)).strip()
    yr = re.search(r"20\d{2}", raw)
    if "q" in raw.lower() and yr:
        q = re.search(r"Q[1-4]", raw, re.I).group(0).upper()
        return f"{q}_{yr.group(0)}"
    if yr:
        return f"FY{yr.group(0)}"
    return raw.lower().replace(" ", "_")


def extract_guidance_from_corpus(
    corpus_df: pd.DataFrame,
    min_confidence: float = 0.45,
) -> pd.DataFrame:
    """Extract structured management guidance items from MD&A and Business paragraphs."""
    target_sections = {"Item 7", "Part I Item 2", "Item 1"}
    sub = corpus_df[corpus_df["section_code"].isin(target_sections)] if not corpus_df.empty else corpus_df

    rows: list[dict[str, Any]] = []
    for _, p in sub.iterrows():
        for s_idx, sent in enumerate(split_sentences(str(p["text"]))):
            if not _FORWARD_CUE_RE.search(sent):
                continue
            matched_metric = None
            for metric_name, pat in _METRIC_PATTERNS:
                if pat.search(sent):
                    matched_metric = metric_name
                    break
            if matched_metric is None:
                continue

            num = _parse_numeric_guidance(sent, matched_metric)
            direction = _infer_direction(sent)
            horizon = _normalize_horizon(sent)

            conf = 0.50
            if num["guidance_type"].startswith("quantitative"):
                conf += 0.30
            elif direction != "neutral":
                conf += 0.15
            if horizon != "unspecified":
                conf += 0.15
            conf = min(round(conf, 2), 0.99)
            if conf < min_confidence:
                continue

            gid = make_deterministic_id(p["paragraph_id"], s_idx, matched_metric)
            rows.append(
                {
                    "guidance_id": gid,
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
                    "metric": matched_metric,
                    "target_horizon": horizon,
                    "guidance_type": num["guidance_type"],
                    "direction": direction,
                    "low_value": num["low_value"],
                    "high_value": num["high_value"],
                    "midpoint_value": num["midpoint_value"],
                    "unit": num["unit"],
                    "qualifier": num["qualifier"],
                    "confidence": conf,
                    "sentence_text": sent,
                }
            )

    return pd.DataFrame(rows)
