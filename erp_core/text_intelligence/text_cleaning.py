"""HTML/iXBRL stripping, boilerplate removal, and text segmentation."""

from __future__ import annotations

import html
import re
import unicodedata

from bs4 import BeautifulSoup, XMLParsedAsHTMLWarning
import warnings

warnings.filterwarnings("ignore", category=XMLParsedAsHTMLWarning)

_BLOCK_TAGS = {"p", "div", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "br", "section"}
_NOISE_TAGS = {"script", "style", "noscript", "head", "title", "meta", "link", "svg"}

_BOILERPLATE_LINE_RE = re.compile(
    r"^(?:"
    r"table\s+of\s+contents"
    r"|page\s+\d+(?:\s+of\s+\d+)?"
    r"|\d{1,3}"
    r"|[-_=•·\s]{3,}"
    r"|form\s+10-[kq]"
    r")$",
    re.IGNORECASE,
)


def html_to_text(raw_html: str) -> str:
    """Convert raw SEC HTML/iXBRL filing content into normalized plain text with line breaks."""
    if not raw_html:
        return ""

    # Fast pre-strip of iXBRL hidden header blocks, scripts, and styles
    cleaned_html = re.sub(
        r"<ix:header\b[^>]*>.*?</ix:header>",
        " ",
        raw_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned_html = re.sub(
        r"<ix:hidden\b[^>]*>.*?</ix:hidden>",
        " ",
        cleaned_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    cleaned_html = re.sub(
        r"<(?:script|style|noscript|svg)\b[^>]*>.*?</(?:script|style|noscript|svg)>",
        " ",
        cleaned_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    # Remove display:none inline spans/divs quickly before DOM text extraction
    cleaned_html = re.sub(
        r"<(div|span)\b[^>]*style=[\"'][^\"']*display\s*:\s*none[^\"']*[\"'][^>]*>.*?</\1>",
        " ",
        cleaned_html,
        flags=re.IGNORECASE | re.DOTALL,
    )
    # Inject newlines around block-level tags in O(N) string pass rather than mutating DOM nodes
    cleaned_html = re.sub(
        r"</?(?:p|div|li|tr|h[1-6]|br|section)\b[^>]*>",
        "\n",
        cleaned_html,
        flags=re.IGNORECASE,
    )

    from lxml import html as lxml_html

    try:
        doc = lxml_html.fromstring(cleaned_html)
        raw_text = doc.text_content()
    except Exception:
        soup = BeautifulSoup(cleaned_html, "lxml")
        raw_text = soup.get_text(separator=" ")

    return clean_filing_text(raw_text)


def clean_filing_text(text: str) -> str:
    """Normalize unicode, whitespace, entities, and remove SEC page/TOC noise."""
    if not text:
        return ""
    text = html.unescape(text)
    text = unicodedata.normalize("NFKC", text)
    text = text.replace("\xa0", " ").replace("\u200b", "").replace("\ufeff", "")
    # Normalize quotes and dashes
    text = text.replace("\u2018", "'").replace("\u2019", "'")
    text = text.replace("\u201c", '"').replace("\u201d", '"')
    text = text.replace("\u2013", "-").replace("\u2014", " - ")

    lines_out: list[str] = []
    for line in text.splitlines():
        compact = re.sub(r"[ \t]+", " ", line).strip()
        if not compact:
            if lines_out and lines_out[-1] != "":
                lines_out.append("")
            continue
        if _BOILERPLATE_LINE_RE.match(compact):
            continue
        lines_out.append(compact)

    joined = "\n".join(lines_out)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined.strip()


def _is_mostly_numeric_or_table_row(text: str) -> bool:
    """Heuristic to drop pure numeric table fragments that add noise to NLP."""
    if not text:
        return True
    alpha_chars = sum(1 for ch in text if ch.isalpha())
    total_non_space = sum(1 for ch in text if not ch.isspace())
    if total_non_space == 0:
        return True
    # Prose should have at least 45% alphabetic characters and >= 8 words
    if alpha_chars / total_non_space < 0.45:
        return True
    words = re.findall(r"[A-Za-z]{2,}", text)
    return len(words) < 6


def split_paragraphs(
    text: str,
    min_chars: int = 60,
    max_chars: int = 8000,
) -> list[str]:
    """Split cleaned text into substantive prose paragraphs."""
    if not text:
        return []

    raw_blocks = re.split(r"\n\s*\n", text)
    paragraphs: list[str] = []
    buffer = ""

    for block in raw_blocks:
        blk = re.sub(r"\s+", " ", block).strip()
        if not blk:
            continue
        # Merge short heading-like lines into the following block if small, else keep standalone
        if len(blk) < min_chars and not blk.endswith("."):
            buffer = f"{buffer} {blk}".strip() if buffer else blk
            continue
        if buffer:
            blk = f"{buffer} {blk}".strip()
            buffer = ""

        if len(blk) < min_chars or _is_mostly_numeric_or_table_row(blk):
            continue

        if len(blk) <= max_chars:
            paragraphs.append(blk)
        else:
            # Chunk overly long blocks cleanly on sentence boundaries
            sents = split_sentences(blk)
            chunk = ""
            for s in sents:
                if len(chunk) + len(s) + 1 <= max_chars:
                    chunk = f"{chunk} {s}".strip()
                else:
                    if len(chunk) >= min_chars and not _is_mostly_numeric_or_table_row(chunk):
                        paragraphs.append(chunk)
                    chunk = s
            if len(chunk) >= min_chars and not _is_mostly_numeric_or_table_row(chunk):
                paragraphs.append(chunk)

    return paragraphs


_SENTENCE_SPLIT_RE = re.compile(
    r"(?<!\bInc)(?<!\bCorp)(?<!\bLtd)(?<!\bCo)(?<!\bU\.S)(?<!\bNo)(?<!\be\.g)(?<!\bi\.e)"
    r"(?<!\bMr)(?<!\bMs)(?<!\bDr)(?<!\bvs)(?<!\bapprox)(?<!\bJan)(?<!\bFeb)(?<!\bMar)"
    r"(?<!\bApr)(?<!\bAug)(?<!\bSep)(?<!\bOct)(?<!\bNov)(?<!\bDec)"
    r"(?<=[\.\?\!])\s+(?=[A-Z0-9\"\(])"
)


def split_sentences(text: str) -> list[str]:
    """Split a paragraph into clean sentences."""
    if not text:
        return []
    compact = re.sub(r"\s+", " ", text).strip()
    parts = _SENTENCE_SPLIT_RE.split(compact)
    return [p.strip() for p in parts if p and len(p.strip()) >= 10]
