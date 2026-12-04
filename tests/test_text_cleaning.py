"""Unit tests for Phase 8 HTML/iXBRL text cleaning and segmentation."""

from erp_core.text_intelligence.text_cleaning import html_to_text, split_paragraphs, split_sentences


def test_html_to_text_strips_ixbrl_and_scripts():
    raw = """
    <html><head><script>var x = 1;</script><style>.a{color:red;}</style></head>
    <body>
      <ix:header><ix:hidden><ix:nonNumeric>HIDDEN_TAG</ix:nonNumeric></ix:hidden></ix:header>
      <div style="display:none">SECRET_HIDDEN</div>
      <p>Revenue increased 15% year over year to $50.2 billion in fiscal 2025 due to cloud adoption.</p>
      <p>Table of Contents</p>
      <p>12</p>
      <p>Operating margin expanded 180 basis points driven by disciplined operating expense management.</p>
    </body></html>
    """
    cleaned = html_to_text(raw)
    assert "HIDDEN_TAG" not in cleaned
    assert "SECRET_HIDDEN" not in cleaned
    assert "var x = 1" not in cleaned
    assert "Table of Contents" not in cleaned
    assert "Revenue increased 15%" in cleaned
    assert "Operating margin expanded 180 basis points" in cleaned


def test_split_paragraphs_filters_numeric_tables():
    text = (
        "2025 2024 2023\n\n"
        "100,200 95,400 88,100 12.3% 14.5%\n\n"
        "We expect capital expenditures to increase in fiscal 2026 to support AI data center infrastructure."
    )
    paras = split_paragraphs(text, min_chars=40)
    assert len(paras) == 1
    assert "capital expenditures" in paras[0]


def test_split_sentences_preserves_abbreviations():
    text = (
        "U.S. revenue grew 12% vs. prior year in fiscal 2025, per Inc. filings. "
        "We expect gross margin to expand in fiscal 2026."
    )
    sents = split_sentences(text)
    assert len(sents) == 2
