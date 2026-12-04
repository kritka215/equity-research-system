"""Unit tests for Phase 8 SEC 10-K / 10-Q section parser across multiple heading structures."""

from erp_core.text_intelligence.filing_parser import parse_filing_sections


def test_parse_10k_skips_toc_and_extracts_body():
    toc = (
        "Item 1. Business ................................................ 1\n"
        "Item 1A. Risk Factors ........................................... 5\n"
        "Item 7. Management's Discussion and Analysis .................... 20\n"
        "Item 7A. Quantitative and Qualitative Disclosures ............... 35\n"
    )
    body_item1 = (
        "\nItem 1. Business\n\n"
        + "We design, manufacture, and market enterprise cloud software and productivity platforms worldwide. " * 12
    )
    body_item1a = (
        "\nItem 1A. Risk Factors\n\n"
        + "Intense competition and rapid technological change could materially and adversely affect our revenue. " * 12
    )
    body_item7 = (
        "\nItem 7. Management's Discussion and Analysis of Financial Condition and Results of Operations\n\n"
        + "Consolidated revenue increased 14% year over year driven by cloud infrastructure demand and pricing. " * 12
    )
    body_item7a = (
        "\nItem 7A. Quantitative and Qualitative Disclosures About Market Risk\n\n"
        + "We are exposed to foreign currency exchange rate risk and interest rate fluctuations on debt. " * 10
    )
    body_item8 = "\nItem 8. Financial Statements and Supplementary Data\nConsolidated Balance Sheets."

    full_text = toc + body_item1 + body_item1a + body_item7 + body_item7a + body_item8
    sections = parse_filing_sections(full_text, form_type="10-K", is_html=False)
    codes = [s.section_code for s in sections]
    assert codes == ["Item 1", "Item 1A", "Item 7", "Item 7A"]
    assert all(s.word_count >= 50 for s in sections)


def test_parse_10q_extracts_mda_and_risk_factors():
    raw = (
        "PART I\n"
        "Item 2. Management's Discussion and Analysis of Financial Condition and Results of Operations\n\n"
        + "Quarterly revenue increased 10% compared to the prior year period due to higher unit volumes. " * 10
        + "\nItem 3. Quantitative and Qualitative Disclosures About Market Risk\n\nMarket risk text.\n"
        + "PART II\n"
        "Item 1A. Risk Factors\n\n"
        + "Supply chain disruptions and tariff policies may adversely affect our gross margins. " * 10
        + "\nItem 6. Exhibits\nExhibit 31.1"
    )
    sections = parse_filing_sections(raw, form_type="10-Q", is_html=False)
    codes = [s.section_code for s in sections]
    assert "Part I Item 2" in codes
    assert "Part II Item 1A" in codes


def test_parse_small_caps_and_multiline_table_cell_headings():
    raw_html = """
    <html><body>
      <table><tr><td>ITEM 1.</td><td><span>B</span><span>USINESS</span></td></tr></table>
      <p>We develop cloud software, productivity suites, and enterprise AI infrastructure globally. """ + ("Enterprise adoption continues to accelerate. " * 10) + """</p>
      <table><tr><td>ITEM 1A.</td><td><span>RI</span><span>SK</span> FACTORS</td></tr></table>
      <p>Cybersecurity threats and intense cloud competition could materially and adversely impact our operating results. """ + ("Regulatory scrutiny continues to rise. " * 10) + """</p>
      <p>ITEM 7.<br/>Management's Discussion and Analysis of Financial Condition and Results of Operations</p>
      <p>Revenue increased 16% year over year driven by intelligent cloud services and enterprise demand. """ + ("Operating margin expanded due to scale. " * 10) + """</p>
      <p>ITEM 8. Financial Statements and Supplementary Data</p>
    </body></html>
    """
    sections = parse_filing_sections(raw_html, form_type="10-K", is_html=True)
    codes = [s.section_code for s in sections]
    assert "Item 1" in codes
    assert "Item 1A" in codes
    assert "Item 7" in codes


def test_parse_integrated_10k_without_item_prefixes_in_body():
    raw = (
        "\nManagement's Discussion and Analysis\n\n"
        + "Consolidated net revenue grew due to data center and foundry demand across global regions. " * 12
        + "\nRisk Factors\n\n"
        + "Semiconductor manufacturing requires substantial capital investment and faces geopolitical export controls. " * 12
        + "\nQuantitative and Qualitative Disclosures About Market Risk\n\n"
        + "We are exposed to interest rate and foreign currency exchange rate fluctuations. " * 10
        + "\nFinancial Statements and Supplementary Data\n"
        + "\nItem 1A.Risk Factors\nPages 48-62\nItem 7.Management's Discussion and Analysis\nPages 20-47\n"
    )
    sections = parse_filing_sections(raw, form_type="10-K", is_html=False)
    codes = [s.section_code for s in sections]
    assert "Item 1A" in codes
    assert "Item 7" in codes
    assert "Item 7A" in codes
