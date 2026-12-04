"""Institutional multi-page Equity Research Report PDF generator.

Produces an 8-page+ sell-side-style PDF report for any supported ticker from
the live Phase 1-10 data bundle without modifying frozen backend outputs.
"""

from __future__ import annotations

import io
import textwrap
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
matplotlib.rcParams["text.parse_math"] = False
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle


NAVY = "#13293d"
TEAL = "#1b4d5c"
BLUE = "#1d4ed8"
EMERALD = "#0f766e"
AMBER = "#b45309"
ROSE = "#be123c"
SLATE_DARK = "#0f172a"
SLATE_MID = "#475569"
SLATE_LIGHT = "#f1f5f9"
BORDER = "#cbd5e1"


def _ccy_sym(ccy: str | None) -> str:
    c = (ccy or "USD").upper()
    if c == "INR":
        return "Rs."  # DejaVu Sans PDF safe symbol
    if c == "EUR":
        return "EUR "
    if c == "GBP":
        return "GBP "
    return "$"


def _fmt_ccy(val: Any, ccy: str | None, decimals: int = 2) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        n = float(val)
    except (TypeError, ValueError):
        return "N/A"
    sym = _ccy_sym(ccy)
    return f"{'-' if n < 0 else ''}{sym}{abs(n):,.{decimals}f}"


def _fmt_m(val: Any, ccy: str | None) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        n = float(val)
    except (TypeError, ValueError):
        return "N/A"
    sym = _ccy_sym(ccy)
    return f"{'-' if n < 0 else ''}{sym}{abs(n):,.1f}M"


def _fmt_pct(val: Any, decimals: int = 1, signed: bool = False) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        n = float(val)
    except (TypeError, ValueError):
        return "N/A"
    prefix = "+" if signed and n > 0 else ""
    return f"{prefix}{n * 100:.{decimals}f}%"


def _fmt_x(val: Any, decimals: int = 2) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        n = float(val)
    except (TypeError, ValueError):
        return "N/A"
    return f"{n:.{decimals}f}x"


def _sanitize(raw: str | None) -> str:
    if not raw:
        return "N/A"
    mapping = {
        "consumer_retail": "Consumer Retail",
        "dcf_fcff_and_comps": "DCF (FCFF) & Comps",
        "residual_income_banking": "Residual Income (Banking)",
        "us_gaap": "US GAAP",
        "us_gaap_bank": "US GAAP (Banking)",
        "ifrs": "IFRS",
        "ind_as": "Ind AS",
        "banking": "Banking",
        "technology": "Technology",
        "consumer_staples": "Consumer Staples",
    }
    key = raw.strip().lower()
    if key in mapping:
        return mapping[key]
    return raw.replace("_", " ").title()


def _new_page(section_header: str, company_label: str, page_num: int, total_pages: int):
    fig = plt.figure(figsize=(8.5, 11.0), facecolor="#ffffff")
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")

    # Left margin accent bar (matching institutional report style)
    ax.add_patch(Rectangle((0, 0), 0.032, 1.0, facecolor=NAVY, edgecolor="none"))

    # Running Header
    ax.text(0.06, 0.962, company_label, fontsize=8.5, color=SLATE_MID, fontweight="bold")
    ax.text(0.95, 0.962, section_header, fontsize=8.5, color=TEAL, fontweight="bold", ha="right")
    ax.plot([0.06, 0.95], [0.952, 0.952], color=TEAL, linewidth=1.0)

    # Running Footer
    ax.plot([0.06, 0.95], [0.052, 0.052], color=BORDER, linewidth=0.7)
    ax.text(
        0.06,
        0.033,
        "Equity Research & Valuation Platform | Analytical & Educational Research Output",
        fontsize=7.5,
        color=SLATE_MID,
    )
    ax.text(0.95, 0.033, f"Page {page_num} of {total_pages}", fontsize=8.0, color=NAVY, fontweight="bold", ha="right")
    return fig, ax


def _draw_section_title(ax, y: float, title: str) -> float:
    ax.text(0.06, y, title, fontsize=13, fontweight="bold", color=NAVY)
    ax.plot([0.06, 0.95], [y - 0.008, y - 0.008], color=NAVY, linewidth=1.2)
    return y - 0.028


def _draw_paragraph(ax, x: float, y: float, text: str, width: int = 104, fontsize: float = 8.8, line_h: float = 0.0165, color: str = SLATE_DARK) -> float:
    wrapped = textwrap.wrap(text or "", width=width)
    for line in wrapped:
        ax.text(x, y, line, fontsize=fontsize, color=color, va="top")
        y -= line_h
    return y - 0.006


def _draw_table(ax, x: float, y: float, col_widths: list[float], headers: list[str], rows: list[list[str]], row_h: float = 0.023, fontsize: float = 7.6, right_align_from: int = 1) -> float:
    total_w = sum(col_widths)
    # Header row
    ax.add_patch(Rectangle((x, y - row_h), total_w, row_h, facecolor=NAVY, edgecolor="none"))
    cx = x
    for i, (h, w) in enumerate(zip(headers, col_widths)):
        ha = "right" if i >= right_align_from else "left"
        tx = cx + w - 0.006 if ha == "right" else cx + 0.006
        ax.text(tx, y - row_h * 0.52, h[:22], fontsize=fontsize, fontweight="bold", color="#ffffff", va="center", ha=ha)
        cx += w
    y -= row_h

    for r_idx, row in enumerate(rows):
        bg = "#ffffff" if r_idx % 2 == 0 else SLATE_LIGHT
        ax.add_patch(Rectangle((x, y - row_h), total_w, row_h, facecolor=bg, edgecolor=BORDER, linewidth=0.4))
        cx = x
        for i, (cell, w) in enumerate(zip(row, col_widths)):
            ha = "right" if i >= right_align_from else "left"
            tx = cx + w - 0.006 if ha == "right" else cx + 0.006
            ax.text(tx, y - row_h * 0.52, str(cell)[:26], fontsize=fontsize, color=SLATE_DARK, va="center", ha=ha)
            cx += w
        y -= row_h
    return y - 0.015


def generate_research_report_pdf_bytes(bundle: dict[str, Any]) -> bytes:
    """Render an 8-page institutional equity research report PDF and return raw PDF bytes."""
    p10 = bundle.get("phase10", {})
    snap = p10.get("company_snapshot") or {}
    bridge = p10.get("valuation_bridge") or {}
    thesis = p10.get("investment_thesis") or {}
    props = p10.get("thesis_propositions") or []
    asm = p10.get("assumption_register") or []
    evd = p10.get("evidence_registry") or []
    macro_drivers = (p10.get("macro_driver_map") or {}).get("drivers") or []
    dq_gate = ((p10.get("research_report") or {}).get("metadata") or {}).get("data_quality_gate") or {}

    fin = bundle.get("financials") or {}
    fc = bundle.get("forecasts") or {}
    val = bundle.get("valuation_details") or {}
    ind = bundle.get("industry") or {}
    forensics = bundle.get("forensics") or []
    nlp = bundle.get("nlp") or {}

    ticker = snap.get("ticker") or bundle.get("ticker") or "TICKER"
    company_name = snap.get("company_name") or ticker
    exchange = snap.get("exchange") or "EXCHANGE"
    ccy = snap.get("reporting_currency") or "USD"
    is_bank = (snap.get("archetype") or "").lower() == "banking"
    val_date = snap.get("valuation_date") or "N/A"
    mkt_price = bridge.get("market_price") or snap.get("market_price")
    base_val = bridge.get("base_implied_value")
    bull_val = bridge.get("bull_implied_value")
    bear_val = bridge.get("bear_implied_value")
    upside = bridge.get("base_vs_market_upside_pct")
    conclusion = thesis.get("conclusion") or "Requires Further Evidence"

    dcf_rows = val.get("dcf_summary") or val.get("dcf_valuation_summary") or []
    ri_rows = val.get("residual_income_summary") or []
    val_gate = dq_gate.get("valuation_outputs") or {}
    has_ifrs16 = any("PROVISIONAL" in str(r.get("status", "")) for r in dcf_rows)
    is_provisional = val_gate.get("status") == "available_with_caveats" or has_ifrs16

    hist = sorted(
        fin.get("jpm_banking_history" if is_bank else "canonical_annual_history") or [],
        key=lambda r: int(float(r.get("fiscal_year") or 0)),
    )
    ratios = sorted(
        fin.get("banking_performance" if is_bank else "performance_ratios") or [],
        key=lambda r: int(float(r.get("fiscal_year") or 0)),
    )
    dupont = sorted(
        fin.get("performance_dupont") or [],
        key=lambda r: int(float(r.get("fiscal_year") or 0)),
    )

    total_pages = 8
    buf = io.BytesIO()
    company_label = f"{company_name} ({exchange}: {ticker})"

    with PdfPages(buf) as pdf:
        # ================= PAGE 1: COVER PAGE =================
        fig = plt.figure(figsize=(8.5, 11.0), facecolor=NAVY)
        ax = fig.add_axes([0, 0, 1, 1])
        ax.set_xlim(0, 1)
        ax.set_ylim(0, 1)
        ax.axis("off")

        ax.add_patch(Rectangle((0, 0.72), 1.0, 0.28, facecolor=TEAL, edgecolor="none", alpha=0.85))
        ax.text(0.08, 0.92, "INSTITUTIONAL EQUITY RESEARCH PLATFORM", fontsize=10.5, color="#cbd5e1", fontweight="bold")
        ax.text(0.08, 0.85, "Equity Research Report", fontsize=22, color="#ffffff", fontweight="bold")
        ax.text(0.08, 0.79, f"{company_name} ({exchange}: {ticker})", fontsize=18, color="#93c5fd", fontweight="bold")
        ax.text(
            0.08,
            0.745,
            f"Sector / Archetype: {_sanitize(snap.get('archetype') or snap.get('sector'))}  |  Valuation Date: {val_date}  |  Currency: {ccy}",
            fontsize=9.5,
            color="#e2e8f0",
        )

        # Cover Snapshot Card
        ax.add_patch(Rectangle((0.08, 0.34), 0.84, 0.31, facecolor="#ffffff", edgecolor="#94a3b8", linewidth=1.2))
        ax.text(0.11, 0.61, "INVESTMENT SNAPSHOT", fontsize=10, fontweight="bold", color=NAVY)
        ax.plot([0.11, 0.89], [0.595, 0.595], color=TEAL, linewidth=1.0)

        cover_items = [
            ("Current Market Price", _fmt_ccy(mkt_price, ccy)),
            ("Base Intrinsic Value", f"{_fmt_ccy(base_val, ccy)}{' (Provisional)' if is_provisional else ''}"),
            ("Implied Upside / Downside", _fmt_pct(upside, 1, True)),
            ("Scenario Range (Bear - Bull)", f"{_fmt_ccy(bear_val, ccy)} - {_fmt_ccy(bull_val, ccy)}"),
            ("Valuation Methodology", _sanitize(bridge.get("valuation_method") or ("residual_income_banking" if is_bank else "dcf_fcff_and_comps"))),
            ("Research Conclusion", conclusion),
        ]
        cy = 0.555
        for k, v in cover_items:
            ax.text(0.11, cy, k, fontsize=10, color=SLATE_MID, fontweight="bold")
            ax.text(0.89, cy, str(v), fontsize=10, color=SLATE_DARK, fontweight="bold", ha="right")
            cy -= 0.036

        if is_provisional:
            ax.add_patch(Rectangle((0.08, 0.24), 0.84, 0.075, facecolor="#fef3c7", edgecolor="#d97706", linewidth=1.0))
            ax.text(0.10, 0.292, "PROVISIONAL VALUATION DISCLOSURE", fontsize=9, fontweight="bold", color="#92400e")
            caveat_txt = val_gate.get("note") or "Provisional DCF pending full IFRS 16 lease-note disclosures."
            ax.text(0.10, 0.262, textwrap.shorten(caveat_txt, width=95), fontsize=8.5, color="#78350f")

        ax.text(
            0.08,
            0.11,
            "DISCLOSURE: Generated automatically from audited filings, frozen quantitative models (Phases 1-10),\n"
            "and structured evidence registers. For analytical and educational research purposes only.",
            fontsize=8.2,
            color="#cbd5e1",
        )
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 2: TOC, EXECUTIVE SUMMARY & INVESTMENT THESIS =================
        fig, ax = _new_page("Executive Summary & Thesis", company_label, 2, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, "1. Executive Summary")
        exec_text = (
            f"{company_name} ({exchange}: {ticker}) is analyzed under the {_sanitize(snap.get('accounting_standard'))} "
            f"accounting framework in {ccy}. As of {val_date}, the stock trades at {_fmt_ccy(mkt_price, ccy)} against a "
            f"Base-case intrinsic value of {_fmt_ccy(base_val, ccy)} ({_fmt_pct(upside, 1, True)} implied upside) using "
            f"{_sanitize(bridge.get('valuation_method') or 'DCF')}. Research conclusion: {conclusion}."
        )
        y = _draw_paragraph(ax, 0.06, y, exec_text)
        if thesis.get("conclusion_rationale"):
            y = _draw_paragraph(ax, 0.06, y, f"Thesis Rationale: {thesis.get('conclusion_rationale')}")

        y = _draw_section_title(ax, y - 0.01, "2. Investment Thesis & Evidence Pillars")
        prop_rows = []
        for p in props[:6]:
            sup = len(p.get("supporting_evidence") or [])
            con = len(p.get("contradicting_evidence") or [])
            prop_rows.append([
                str(p.get("category") or "")[:20],
                textwrap.shorten(str(p.get("claim") or ""), width=42),
                f"{sup} Sup / {con} Con",
                "Insuff. Evid." if "insufficient" in str(p.get("confidence_level") or "").lower() else str(p.get("confidence_level") or "Med"),
            ])
        if prop_rows:
            y = _draw_table(ax, 0.06, y, [0.18, 0.45, 0.13, 0.13], ["Pillar", "Core Claim", "Evidence", "Conf."], prop_rows, right_align_from=2)

        y = _draw_section_title(ax, y - 0.01, "Report Contents (18-Section Institutional Structure)")
        toc_rows = [
            ["1-2", "Executive Summary & Investment Thesis", "Page 2", "9", "Financial Overview & Ratios", "Page 5"],
            ["3-5", "Company Overview, Industry & TAM", "Page 3", "10-11", "Forecasts & DCF / RI Valuation", "Page 6"],
            ["6-8", "Peers, Catalysts, Risks & Operating", "Page 4", "12-14", "Valuation Summary, Comps & Scenarios", "Page 7"],
            ["15-16", "Forensic Quality & Filings/NLP", "Page 8", "17-18", "Assumptions, Limitations & Sources", "Page 8"],
        ]
        _draw_table(ax, 0.06, y, [0.06, 0.30, 0.08, 0.07, 0.30, 0.08], ["Sec", "Topic", "Pg", "Sec", "Topic", "Pg"], toc_rows, right_align_from=99)
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 3: COMPANY OVERVIEW, INDUSTRY & TAM =================
        fig, ax = _new_page("Company & Industry Overview", company_label, 3, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, "3. Company Overview & Segment Breakdown")
        peers_txt = ", ".join(snap.get("peers") or []) or "Peer set configured in benchmarking module"
        y = _draw_paragraph(
            ax,
            0.06,
            y,
            f"Business Classification: {_sanitize(snap.get('archetype') or snap.get('sector'))}. Configured Peer Group: {peers_txt}. "
            f"Accounting Basis: {_sanitize(snap.get('accounting_standard'))}.",
        )

        seg_rows = ind.get("nke_segment_economics") or ind.get("ads_segment_disclosures") or []
        if seg_rows:
            geo_rows = [r for r in seg_rows if "geo" in str(r.get("dimension", "")).lower()] or seg_rows
            latest_fy = max(int(float(r.get("fiscal_year") or 0)) for r in geo_rows)
            latest_segs = [r for r in geo_rows if int(float(r.get("fiscal_year") or 0)) == latest_fy][:6]
            if latest_segs:
                seg_chart_ax = fig.add_axes([0.18, 0.56, 0.74, 0.19])
                names = [str(r.get("segment_name") or "")[:18] for r in latest_segs]
                vals = [float(r.get("revenue_usd_m") or r.get("revenue_local_m") or 0) for r in latest_segs]
                seg_chart_ax.barh(names[::-1], vals[::-1], color=TEAL)
                seg_chart_ax.set_title(f"Latest Disclosed Segment / Geographic Revenue (FY{latest_fy}, {ccy}M)", fontsize=9.5, fontweight="bold", color=NAVY)
                seg_chart_ax.tick_params(axis="both", labelsize=8)
                seg_chart_ax.grid(axis="x", linestyle="--", alpha=0.4)
                y = 0.52
        else:
            y = _draw_paragraph(
                ax,
                0.06,
                y,
                "Segment Disclosure Limitation: Standardized segment/geographic revenue tables are not disclosed in the processed CSV panel for this ticker; consolidated figures are used.",
                color=AMBER,
            )

        y = _draw_section_title(ax, y, "4. Industry Overview & 5. Market Trends / TAM")
        ms_rows = ind.get("market_share_universe") or []
        if ms_rows:
            top_ms = sorted(ms_rows, key=lambda r: float(r.get("tracked_universe_share") or 0), reverse=True)[:7]
            ms_table = [
                [
                    str(r.get("ticker") or ""),
                    str(r.get("peer_group") or "")[:18],
                    _fmt_m(r.get("revenue_usd_m"), "USD"),
                    _fmt_pct(r.get("tracked_universe_share"), 1),
                    str(r.get("tam_share_status") or "Tracked"),
                ]
                for r in top_ms
            ]
            y = _draw_table(ax, 0.06, y, [0.12, 0.22, 0.16, 0.14, 0.25], ["Ticker", "Peer Group", "Revenue", "Univ. Share", "TAM Status"], ms_table, right_align_from=2)
        else:
            y = _draw_paragraph(ax, 0.06, y, "Industry structure is evaluated via cross-industry peer benchmarking and macro transmission drivers in Section 6 & 9.")
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 4: COMPETITIVE LANDSCAPE, CATALYSTS, RISKS & OPERATING =================
        fig, ax = _new_page("Competitive Positioning & Risks", company_label, 4, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, "6. Competitive Landscape & Strategic Positioning")
        peer_rows = (
            ind.get("competitive_positioning_matrix")
            or ind.get("tech_peer_benchmarking")
            or ind.get("fmcg_peer_benchmarking")
            or ind.get("cross_industry_comparison")
            or []
        )
        if peer_rows:
            keys = list(peer_rows[0].keys())[:5]
            p_tbl = [[str(r.get(k) or "N/A")[:20] for k in keys] for r in peer_rows[:7]]
            w = 0.89 / len(keys)
            y = _draw_table(ax, 0.06, y, [w] * len(keys), [k.replace("_", " ").title() for k in keys], p_tbl, right_align_from=2)

        y = _draw_section_title(ax, y - 0.01, "7. Catalysts & Key Risks")
        risk_rows = ind.get("industry_risk_register") or []
        if risk_rows:
            r_tbl = [
                [str(r.get("category") or "")[:16], textwrap.shorten(str(r.get("risk_name") or ""), width=34), str(r.get("likelihood") or ""), str(r.get("impact") or "")]
                for r in risk_rows[:5]
            ]
            y = _draw_table(ax, 0.06, y, [0.18, 0.45, 0.13, 0.13], ["Category", "Risk / Catalyst", "Likelihood", "Impact"], r_tbl, right_align_from=99)
        else:
            for p in props[:4]:
                if p.get("contradicting_evidence"):
                    y = _draw_paragraph(ax, 0.06, y, f"- Risk ({p.get('category')}): {p['contradicting_evidence'][0]}")

        y = _draw_section_title(ax, y - 0.01, f"8. Sector Operating Analysis ({_sanitize(snap.get('archetype'))})")
        if is_bank and ratios:
            b_tbl = [
                [
                    f"FY{r.get('fiscal_year')}",
                    _fmt_pct(r.get("nim_on_avg_assets"), 2),
                    _fmt_pct(r.get("cost_to_income_ratio"), 1),
                    _fmt_pct(r.get("provision_to_loans"), 2),
                    _fmt_pct(r.get("loans_to_deposits"), 1),
                    _fmt_pct(r.get("roe"), 1),
                ]
                for r in ratios[-5:]
            ]
            _draw_table(ax, 0.06, y, [0.12, 0.15, 0.16, 0.16, 0.16, 0.14], ["Period", "NIM", "Cost/Inc", "Prov/Loans", "Loans/Dep", "ROE"], b_tbl)
        elif ratios:
            op_tbl = [
                [
                    f"FY{r.get('fiscal_year')}",
                    _fmt_pct(r.get("gross_margin"), 1),
                    _fmt_pct(r.get("ebit_margin"), 1),
                    _fmt_pct(r.get("net_margin"), 1),
                    _fmt_x(r.get("cfo_to_net_income"), 2),
                    _fmt_pct(r.get("roe"), 1),
                ]
                for r in ratios[-5:]
            ]
            _draw_table(ax, 0.06, y, [0.12, 0.15, 0.15, 0.15, 0.16, 0.16], ["Period", "Gross Mgn", "EBIT Mgn", "Net Mgn", "CFO / NI", "ROE"], op_tbl)
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 5: FINANCIAL OVERVIEW (CHART + STATEMENTS + DUPONT) =================
        fig, ax = _new_page("Financial Overview", company_label, 5, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, f"9. Financial Overview ({ccy} Millions)")

        h_tail = hist[-5:]
        if h_tail:
            cax = fig.add_axes([0.10, 0.65, 0.80, 0.22])
            fys = [f"FY{r.get('fiscal_year')}" for r in h_tail]
            revs = [float(r.get("revenue") or r.get("total_revenue") or r.get("net_interest_income") or 0) for r in h_tail]
            nis = [float(r.get("net_income_continuing") or r.get("net_income") or r.get("net_income_common") or 0) for r in h_tail]
            x_idx = list(range(len(fys)))
            cax.bar([i - 0.18 for i in x_idx], revs, width=0.35, color=NAVY, label="Revenue / NII")
            cax.bar([i + 0.18 for i in x_idx], nis, width=0.35, color=EMERALD, label="Net Income")
            cax.set_xticks(x_idx)
            cax.set_xticklabels(fys, fontsize=8)
            cax.set_title(f"Historical Scale & Earnings ({ccy}M)", fontsize=9.5, fontweight="bold", color=NAVY)
            cax.legend(fontsize=7.5, loc="upper left")
            cax.grid(axis="y", linestyle="--", alpha=0.4)
            y = 0.59

            fin_rows = []
            for r in h_tail:
                fin_rows.append([
                    f"FY{r.get('fiscal_year')}",
                    _fmt_m(r.get("revenue") or r.get("total_revenue") or r.get("net_interest_income"), ccy),
                    _fmt_m(r.get("gross_profit") or r.get("non_interest_income"), ccy),
                    _fmt_m(r.get("operating_income") or r.get("provision_for_credit_losses"), ccy),
                    _fmt_m(r.get("net_income_continuing") or r.get("net_income") or r.get("net_income_common"), ccy),
                    _fmt_m(r.get("total_assets"), ccy),
                ])
            headers = (
                ["FY", "NII / Rev", "Non-Int Inc", "Provisions", "Net Inc (Com)", "Total Assets"]
                if is_bank
                else ["FY", "Revenue", "Gross Profit", "EBIT", "Net Income", "Total Assets"]
            )
            y = _draw_table(ax, 0.06, y, [0.11, 0.16, 0.16, 0.15, 0.16, 0.15], headers, fin_rows)

        if dupont:
            d_tail = dupont[-4:]
            d_rows = [
                [
                    f"FY{r.get('fiscal_year')}",
                    _fmt_pct(r.get("net_margin"), 1),
                    _fmt_x(r.get("asset_turnover"), 2),
                    _fmt_x(r.get("equity_multiplier"), 2),
                    _fmt_pct(r.get("roe_3step"), 1),
                    _fmt_x(r.get("tax_burden"), 2),
                    _fmt_pct(r.get("roe_5step"), 1),
                ]
                for r in d_tail
            ]
            ax.text(0.06, y, "DuPont ROE Decomposition (3-Step & 5-Step)", fontsize=9.5, fontweight="bold", color=NAVY)
            _draw_table(ax, 0.06, y - 0.015, [0.11, 0.13, 0.13, 0.14, 0.13, 0.12, 0.13], ["FY", "Net Mgn", "Turnover", "Eq Mult", "3-Step ROE", "Tax Burden", "5-Step ROE"], d_rows)
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 6: FORECASTS & DCF / RESIDUAL INCOME =================
        fig, ax = _new_page("Forecasts & Intrinsic Valuation", company_label, 6, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, "10. Forecasts & Operating Assumptions")

        base_inc = fc.get("forecast_base_income") or []
        if base_inc:
            f_rows = [
                [
                    f"FY{r.get('fiscal_year') or r.get('year') or r.get('Year') or ''}",
                    _fmt_m(r.get("revenue"), ccy),
                    _fmt_pct(r.get("revenue_growth") or r.get("growth"), 1, True),
                    _fmt_m(r.get("ebit") or r.get("operating_income"), ccy),
                    _fmt_pct(r.get("ebit_margin"), 1),
                    _fmt_m(r.get("net_income"), ccy),
                ]
                for r in base_inc[:5]
            ]
            y = _draw_table(ax, 0.06, y, [0.13, 0.17, 0.14, 0.16, 0.13, 0.16], ["Forecast FY", "Revenue", "Growth", "EBIT", "EBIT Mgn", "Net Income"], f_rows)
        elif is_bank:
            y = _draw_paragraph(ax, 0.06, y, "Banking Archetype: Forward projections use the 5-year Residual Income book-value & ROE schedule below rather than industrial FCFF.")

        y = _draw_section_title(ax, y - 0.01, "11. Discounted Cash Flow / Residual Income Model")
        if ri_rows:
            ri = ri_rows[0]
            ri_sched = val.get("residual_income_schedule") or []
            if ri_sched:
                s_rows = [
                    [
                        f"FY{r.get('fiscal_year') or r.get('year') or ''}",
                        _fmt_m(r.get("bv_beg"), ccy),
                        _fmt_pct(r.get("roe"), 1),
                        _fmt_m(r.get("net_income"), ccy),
                        _fmt_m(r.get("equity_charge"), ccy),
                        _fmt_m(r.get("residual_income"), ccy),
                    ]
                    for r in ri_sched[:5]
                ]
                y = _draw_table(ax, 0.06, y, [0.12, 0.16, 0.12, 0.16, 0.16, 0.17], ["Year", "Beg BV", "ROE", "Net Inc", "Eq Charge", "Res. Inc."], s_rows)
            y = _draw_paragraph(ax, 0.06, y, f"Cost of Equity: {_fmt_pct(ri.get('ke'), 2)} | Implied Equity Value/Share: {_fmt_ccy(base_val, ccy)}")
        elif dcf_rows:
            d0 = dcf_rows[0]
            dcf_tbl = []
            for r in dcf_rows[:5]:
                dcf_tbl.append([
                    str(r.get("methodology") or r.get("scenario") or "DCF Base")[:28],
                    _fmt_pct(r.get("wacc"), 2),
                    _fmt_pct(r.get("terminal_growth") or r.get("terminal_g"), 2),
                    _fmt_m(r.get("enterprise_value") or r.get("ev_eur_m"), ccy),
                    _fmt_ccy(r.get("intrinsic_value_per_share") or r.get("value_per_share_eur"), ccy),
                ])
            y = _draw_table(ax, 0.06, y, [0.32, 0.12, 0.12, 0.17, 0.16], ["Methodology", "WACC", "Term. g", "EV", "Value/Sh"], dcf_tbl)
            if has_ifrs16:
                y = _draw_paragraph(ax, 0.06, y, "PROVISIONAL_UNADJUSTED_IFRS16: Compare unadjusted Gordon Growth against Method A Diagnostic (CapEx + Lease = D&A).", color=AMBER)
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 7: VALUATION SUMMARY, COMPS & SCENARIOS =================
        fig, ax = _new_page("Valuation Summary & Scenarios", company_label, 7, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, "12. Valuation Summary & Football Field Range")

        if bear_val is not None and base_val is not None and bull_val is not None:
            fax = fig.add_axes([0.14, 0.67, 0.76, 0.19])
            labels = ["Bear Case", "Base Case", "Bull Case"]
            vals = [float(bear_val), float(base_val), float(bull_val)]
            fax.barh(labels, vals, color=[ROSE, NAVY, EMERALD], height=0.5)
            if mkt_price is not None:
                fax.axvline(float(mkt_price), color=AMBER, linestyle="--", linewidth=1.8, label=f"Market Price ({_fmt_ccy(mkt_price, ccy)})")
                fax.legend(fontsize=8)
            fax.set_title(f"Scenario Implied Share Price vs. Market Price ({ccy}/sh)", fontsize=9.5, fontweight="bold", color=NAVY)
            fax.tick_params(axis="both", labelsize=8)
            fax.grid(axis="x", linestyle="--", alpha=0.4)
            y = 0.61

        y = _draw_section_title(ax, y, "13. Public Company Comparables")
        comps_peers = val.get("comps_peer_multiples") or []
        if comps_peers:
            c_rows = [
                [
                    str(r.get("ticker") or ""),
                    _fmt_m(r.get("market_cap"), ccy),
                    _fmt_x(r.get("ev_to_ebitda") or r.get("ev_ebitda"), 1),
                    _fmt_x(r.get("ev_to_revenue") or r.get("ev_sales"), 2),
                    _fmt_x(r.get("pe_ratio") or r.get("pe"), 1),
                ]
                for r in comps_peers[:6]
            ]
            y = _draw_table(ax, 0.06, y, [0.16, 0.22, 0.17, 0.17, 0.17], ["Peer", "Market Cap", "EV/EBITDA", "EV/Sales", "P/E"], c_rows)
        else:
            y = _draw_paragraph(ax, 0.06, y, "Comparable trading multiples are reported separately in the Valuation & Peers module where available; intrinsic DCF/RI anchors the target price.")

        y = _draw_section_title(ax, y - 0.01, "14. Investment Scenarios (Bear / Base / Bull)")
        scens = (p10.get("scenario_analysis") or {}).get("scenarios") or {}
        if scens:
            sc_rows = []
            for k in ["bear", "base", "bull"]:
                s = scens.get(k) or {}
                iv = s.get("implied_value_per_share")
                up = (float(iv) - float(mkt_price)) / float(mkt_price) if iv and mkt_price else None
                sc_rows.append([k.upper(), _fmt_ccy(iv, ccy), _fmt_pct(up, 1, True), textwrap.shorten(str(s.get("narrative") or s.get("description") or "Model scenario parameters"), width=42)])
            _draw_table(ax, 0.06, y, [0.10, 0.16, 0.14, 0.49], ["Case", "Implied Value", "vs. Market", "Key Scenario Conditions"], sc_rows, right_align_from=1)
        pdf.savefig(fig)
        plt.close(fig)

        # ================= PAGE 8: FORENSICS, FILINGS/NLP, ASSUMPTIONS & DISCLOSURES =================
        fig, ax = _new_page("Forensics, Assumptions & Disclosures", company_label, 8, total_pages)
        y = 0.925
        y = _draw_section_title(ax, y, "15. Forensic Accounting & 16. Filings / NLP Intelligence")
        if is_bank:
            y = _draw_paragraph(ax, 0.06, y, "Forensics: Banking archetype excluded from industrial Beneish M-Score, Sloan Accruals, and Altman Z-Score models.")
        elif forensics:
            fl = forensics[-1]
            y = _draw_paragraph(
                ax,
                0.06,
                y,
                f"Latest Forensics (FY{fl.get('fiscal_year')}): Beneish M-Score = {fl.get('m_score')} ({fl.get('beneish_flag')}), "
                f"Sloan Accrual = {_fmt_pct(fl.get('accrual_ratio'), 2)}, Piotroski F-Score = {fl.get('f_score_total')}/9, "
                f"Altman Z = {fl.get('z_score')} ({fl.get('distress_zone')}). Screening diagnostics only.",
            )
        else:
            y = _draw_paragraph(ax, 0.06, y, "Forensics: Ticker not covered in Phase 7 US forensic panel.")

        filings = nlp.get("filing_metadata") or []
        if filings:
            y = _draw_paragraph(
                ax,
                0.06,
                y,
                f"Filings & NLP: {len(filings)} SEC filings indexed, {len(nlp.get('guidance_timeline') or [])} guidance items, "
                f"{len(nlp.get('risk_factor_changes') or [])} YoY risk changes. Note: FinBERT remains unavailable_dependency.",
            )
        else:
            y = _draw_paragraph(ax, 0.06, y, "Filings & NLP: Ticker not included in Phase 8 12-company SEC text-intelligence subset.")

        y = _draw_section_title(ax, y - 0.005, "17. Reconciled Assumption Register & 18. Disclosures")
        asm_rows = [
            [
                textwrap.shorten(str(a.get("assumption_name") or ""), width=28),
                str(a.get("source_type") or ""),
                str(a.get("base_case_value") or ""),
                "YES" if a.get("valuation_incorporated") else "NO",
                textwrap.shorten(str(a.get("source_reference") or ""), width=26),
            ]
            for a in asm[:8]
        ]
        if asm_rows:
            y = _draw_table(ax, 0.06, y, [0.27, 0.16, 0.12, 0.10, 0.24], ["Assumption", "Class", "Base", "In Val.", "Source"], asm_rows, row_h=0.021, right_align_from=2)

        y = _draw_paragraph(
            ax,
            0.06,
            y,
            f"Sources & Limitations: Data sourced from SEC/exchange filings, FRED macro series, and frozen Phase 1-10 models "
            f"(Valuation Date: {val_date}, Evidence Items: {len(evd)}, Macro Drivers: {len(macro_drivers)}). "
            "Academic & analytical research use only; not investment advice.",
            fontsize=8.0,
            color=SLATE_MID,
        )
        pdf.savefig(fig)
        plt.close(fig)

    buf.seek(0)
    return buf.read()
