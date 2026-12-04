"""SEC 10-K and 10-Q section boundary parser supporting standard, small-caps, multi-line, and integrated 10-K headings."""

from __future__ import annotations

from dataclasses import dataclass
import re

from erp_core.text_intelligence.text_cleaning import html_to_text, split_paragraphs


@dataclass
class ParsedSection:
    """Structured representation of an extracted SEC filing section."""

    section_code: str
    section_name: str
    raw_text: str
    paragraphs: list[str]
    word_count: int
    char_count: int


# Tolerate no-space ("Item 1A.Risk"), multi-line ("Item 2.\nManagement's..."), and small-caps ("RI SK", "B USINESS")
_SEP = r"[\.\:\-\u2013\u2014\s]*"
_10K_SECTION_SPECS: list[tuple[str, str, re.Pattern[str], re.Pattern[str], re.Pattern[str] | None, re.Pattern[str] | None]] = [
    (
        "Item 1",
        "Business",
        re.compile(rf"(?:^|\n)\s*item\s+1{_SEP}b\s*usiness\b", re.IGNORECASE),
        re.compile(rf"(?:^|\n)\s*item\s+1a{_SEP}r\s*i\s*s\s*k\s+factors\b", re.IGNORECASE),
        re.compile(r"(?:^|\n)\s*(?:our\s+business|business\s+overview|our\s+strategy)\s*(?:\n|$)", re.IGNORECASE),
        re.compile(
            r"(?:^|\n)\s*(?:our\s+capital|management.{0,8}s\s+discussion\s+and\s+analysis|risk\s+factors)\s*(?:\n|$)",
            re.IGNORECASE,
        ),
    ),
    (
        "Item 1A",
        "Risk Factors",
        re.compile(rf"(?:^|\n)\s*item\s+1a{_SEP}r\s*i\s*s\s*k\s+factors\b", re.IGNORECASE),
        re.compile(
            rf"(?:^|\n)\s*item\s+(?:1b|1c|2){_SEP}(?:unresolved|cybersecurity|properties)\b",
            re.IGNORECASE,
        ),
        re.compile(r"(?:^|\n)\s*risk\s+factors\s*(?:\n|$)", re.IGNORECASE),
        re.compile(
            r"(?:^|\n)\s*(?:properties|quantitative\s+and\s+qualitative|financial\s+statements)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Item 7",
        "Management's Discussion and Analysis",
        re.compile(
            rf"(?:^|\n)\s*item\s+7{_SEP}management.{{0,8}}s\s+discussion\s+and\s+analysis\b",
            re.IGNORECASE,
        ),
        re.compile(
            rf"(?:^|\n)\s*item\s+(?:7a|8){_SEP}(?:quantitative|financial\s+statements)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?:^|\n)\s*management.{0,8}s\s+discussion\s+and\s+analysis(?:\s+of\s+financial\s+condition[^\n]*)?\s*(?:\n|$)",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?:^|\n)\s*(?:risk\s+factors|quantitative\s+and\s+qualitative|financial\s+statements\s+and\s+supplementary)\b",
            re.IGNORECASE,
        ),
    ),
    (
        "Item 7A",
        "Quantitative and Qualitative Disclosures About Market Risk",
        re.compile(
            rf"(?:^|\n)\s*item\s+7a{_SEP}quantitative\s+and\s+qualitative\b",
            re.IGNORECASE,
        ),
        re.compile(rf"(?:^|\n)\s*item\s+8{_SEP}financial\s+statements\b", re.IGNORECASE),
        re.compile(
            r"(?:^|\n)\s*quantitative\s+and\s+qualitative\s+disclosures\s+about\s+market\s+risk\s*(?:\n|$)",
            re.IGNORECASE,
        ),
        re.compile(r"(?:^|\n)\s*(?:risk\s+factors|financial\s+statements\s+and\s+supplementary)\b", re.IGNORECASE),
    ),
]

_10Q_SECTION_SPECS: list[tuple[str, str, re.Pattern[str], re.Pattern[str], re.Pattern[str] | None, re.Pattern[str] | None]] = [
    (
        "Part I Item 2",
        "Management's Discussion and Analysis (10-Q)",
        re.compile(
            rf"(?:^|\n)\s*item\s+2{_SEP}management.{{0,8}}s\s+discussion\s+and\s+analysis\b",
            re.IGNORECASE,
        ),
        re.compile(
            rf"(?:^|\n)\s*item\s+(?:3|4){_SEP}(?:quantitative|controls)\b",
            re.IGNORECASE,
        ),
        re.compile(
            r"(?:^|\n)\s*management.{0,8}s\s+discussion\s+and\s+analysis(?:\s+of\s+financial\s+condition[^\n]*)?\s*(?:\n|$)",
            re.IGNORECASE,
        ),
        re.compile(r"(?:^|\n)\s*(?:quantitative\s+and\s+qualitative|controls\s+and\s+procedures|part\s+ii)\b", re.IGNORECASE),
    ),
    (
        "Part II Item 1A",
        "Risk Factors (10-Q)",
        re.compile(rf"(?:^|\n)\s*item\s+1a{_SEP}r\s*i\s*s\s*k\s+factors\b", re.IGNORECASE),
        re.compile(
            rf"(?:^|\n)\s*item\s+(?:2|3|4|5|6){_SEP}(?:unregistered|defaults|mine|other|exhibits)\b",
            re.IGNORECASE,
        ),
        re.compile(r"(?:^|\n)\s*risk\s+factors\s*(?:\n|$)", re.IGNORECASE),
        re.compile(r"(?:^|\n)\s*(?:unregistered\s+sales|exhibits)\b", re.IGNORECASE),
    ),
]


def _select_body_span(
    text: str,
    start_pattern: re.Pattern[str],
    end_pattern: re.Pattern[str],
    min_section_chars: int = 400,
) -> tuple[int, int] | None:
    """Find the longest body span between start_pattern and end_pattern, skipping TOC entries."""
    starts = [m.start() for m in start_pattern.finditer(text)]
    if not starts:
        return None
    ends = [m.start() for m in end_pattern.finditer(text)]

    best_span: tuple[int, int] | None = None
    best_len = 0

    for s in starts:
        candidate_ends = [e for e in ends if e > s + 50]
        e = candidate_ends[0] if candidate_ends else min(len(text), s + 250_000)
        span_len = e - s
        if span_len >= min_section_chars and span_len > best_len:
            best_len = span_len
            best_span = (s, e)

    return best_span


def parse_filing_sections(
    raw_html_or_text: str,
    form_type: str = "10-K",
    is_html: bool = True,
    min_paragraph_chars: int = 60,
    max_paragraph_chars: int = 8000,
) -> list[ParsedSection]:
    """Parse key analytical sections from a 10-K or 10-Q filing."""
    plain = html_to_text(raw_html_or_text) if is_html else raw_html_or_text
    if not plain:
        return []

    specs = _10K_SECTION_SPECS if form_type.upper().startswith("10-K") else _10Q_SECTION_SPECS
    results: list[ParsedSection] = []

    for code, name, start_pat, end_pat, fb_start, fb_end in specs:
        used_fallback = False
        span = _select_body_span(plain, start_pat, end_pat)
        if span is None and fb_start is not None and fb_end is not None:
            span = _select_body_span(plain, fb_start, fb_end)
            used_fallback = span is not None
        if span is None:
            continue
        out_code = f"{code} Equivalent" if (used_fallback and code == "Item 1") else code
        out_name = f"{name} (Equivalent Business Overview)" if (used_fallback and code == "Item 1") else name
        raw_sec = plain[span[0] : span[1]].strip()
        paragraphs = split_paragraphs(
            raw_sec,
            min_chars=min_paragraph_chars,
            max_chars=max_paragraph_chars,
        )
        if not paragraphs:
            continue
        word_count = sum(len(p.split()) for p in paragraphs)
        results.append(
            ParsedSection(
                section_code=out_code,
                section_name=out_name,
                raw_text=raw_sec,
                paragraphs=paragraphs,
                word_count=word_count,
                char_count=len(raw_sec),
            )
        )

    return results
