"""Minimal Streamlit entrypoint for the Equity Research & Valuation Platform."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.api.report_pdf import generate_research_report_pdf_bytes
from src.api.server import list_companies, load_company_bundle

st.set_page_config(
    page_title="Equity Research & Valuation Platform",
    layout="wide",
)

PRIMARY_TICKERS = ["NKE", "MSFT", "HINDUNILVR.NS", "JPM", "ADS.DE"]


@st.cache_data(show_spinner=False)
def _load_catalog() -> list[dict]:
    return list_companies()


@st.cache_data(show_spinner=False)
def _load_bundle(ticker: str) -> dict:
    return load_company_bundle(ticker)


def _fmt_ccy(val: object, ccy: str) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        n = float(val)
    except (TypeError, ValueError):
        return "N/A"
    sym = {"INR": "₹", "EUR": "€", "GBP": "£"}.get((ccy or "USD").upper(), "$")
    return f"{'-' if n < 0 else ''}{sym}{abs(n):,.2f}"


def _fmt_pct(val: object, decimals: int = 1, signed: bool = False) -> str:
    if val is None or val == "":
        return "N/A"
    try:
        n = float(val)
    except (TypeError, ValueError):
        return "N/A"
    prefix = "+" if signed and n > 0 else ""
    return f"{prefix}{n * 100:.{decimals}f}%"


def main() -> None:
    st.title("Equity Research & Valuation Platform")
    st.caption("Institutional Multi-Archetype Research Workstation · Phases 1–10 Frozen Backend")

    try:
        catalog = _load_catalog()
    except Exception as exc:
        st.error(f"Failed to load company catalog: {exc}")
        return

    all_tickers = [c["ticker"] for c in catalog] or PRIMARY_TICKERS
    default_idx = all_tickers.index("NKE") if "NKE" in all_tickers else 0

    with st.sidebar:
        st.header("Coverage Selection")
        selected = st.selectbox("Select Ticker", options=all_tickers, index=default_idx)
        st.caption("Primary validation cases: NKE, MSFT, HINDUNILVR.NS, JPM, ADS.DE")

    try:
        bundle = _load_bundle(selected)
    except Exception as exc:
        st.error(f"Could not load research bundle for {selected}: {exc}")
        return

    p10 = bundle.get("phase10") or {}
    snap = p10.get("company_snapshot") or {}
    bridge = p10.get("valuation_bridge") or {}
    thesis = p10.get("investment_thesis") or {}
    ccy = snap.get("reporting_currency") or "USD"
    is_bank = (snap.get("archetype") or "").lower() == "banking"

    # Header & KPI Strip
    st.subheader(f"{snap.get('company_name', selected)} ({snap.get('exchange', 'US')}: {snap.get('ticker', selected)})")
    st.caption(
        f"Archetype: {snap.get('archetype', 'N/A')} · Standard: {snap.get('accounting_standard', 'N/A')} · "
        f"Currency: {ccy} · Valuation Date: {snap.get('valuation_date', 'N/A')}"
    )

    k1, k2, k3, k4 = st.columns(4)
    k1.metric("Market Price", _fmt_ccy(snap.get("market_price"), ccy))
    k2.metric("Base Intrinsic Value", _fmt_ccy(bridge.get("base_implied_value"), ccy))
    k3.metric("Implied Upside", _fmt_pct(bridge.get("base_vs_market_upside_pct"), 1, signed=True))
    k4.metric("Thesis Conclusion", thesis.get("conclusion") or "N/A")

    tabs = st.tabs([
        "Overview & Thesis",
        "Financials & Ratios",
        "Forecasts",
        "Valuation & Assumptions",
        "Forensics & Filings",
        "PDF Report",
    ])

    with tabs[0]:
        st.markdown(f"**Thesis Rationale:** {thesis.get('conclusion_rationale') or 'Not available.'}")
        props = p10.get("thesis_propositions") or []
        if props:
            st.dataframe(
                pd.DataFrame([
                    {
                        "Pillar": p.get("category"),
                        "Claim": p.get("claim"),
                        "Supporting": len(p.get("supporting_evidence") or []),
                        "Contradicting": len(p.get("contradicting_evidence") or []),
                        "Confidence": p.get("confidence_level"),
                    }
                    for p in props
                ]),
                width="stretch",
                hide_index=True,
            )

    with tabs[1]:
        fin = bundle.get("financials") or {}
        hist = fin.get("jpm_banking_history" if is_bank else "canonical_annual_history") or []
        ratios = fin.get("banking_performance" if is_bank else "performance_ratios") or []
        if hist:
            st.markdown("**Historical Financial Statements**")
            st.dataframe(pd.DataFrame(hist), width="stretch", hide_index=True)
        else:
            st.info("No historical financial statement rows available for this ticker.")
        if ratios:
            st.markdown("**Performance Ratios**")
            st.dataframe(pd.DataFrame(ratios), width="stretch", hide_index=True)

    with tabs[2]:
        fc = bundle.get("forecasts") or {}
        base_inc = fc.get("forecast_base_income") or []
        if base_inc:
            st.markdown("**Base-Case Income Forecast**")
            st.dataframe(pd.DataFrame(base_inc), width="stretch", hide_index=True)
        elif is_bank:
            st.info("Banking archetype uses the 5-year Residual Income schedule under Valuation & Assumptions.")
        else:
            st.info("No standalone forecast rows available for this ticker.")

    with tabs[3]:
        val = bundle.get("valuation_details") or {}
        for vkey in ("dcf_valuation_summary", "dcf_summary", "residual_income_summary", "residual_income_schedule"):
            rows = val.get(vkey)
            if rows:
                st.markdown(f"**{vkey.replace('_', ' ').title()}**")
                st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
        asm = p10.get("assumption_register") or []
        if asm:
            st.markdown("**Reconciled Assumption Register**")
            st.dataframe(
                pd.DataFrame([
                    {
                        "Assumption": a.get("assumption_name"),
                        "Class": a.get("source_type"),
                        "Base": a.get("base_case_value"),
                        "Unit": a.get("unit"),
                        "In Valuation": "YES" if a.get("valuation_incorporated") else "NO",
                        "Source": a.get("source_reference"),
                    }
                    for a in asm
                ]),
                width="stretch",
                hide_index=True,
            )

    with tabs[4]:
        forensics = bundle.get("forensics") or []
        if is_bank:
            st.info("Banking archetype is excluded from industrial Beneish/Sloan/Altman forensic models.")
        elif forensics:
            st.markdown("**Forensic Accounting Panel**")
            st.dataframe(pd.DataFrame(forensics), width="stretch", hide_index=True)
        else:
            st.info("No Phase 7 forensic rows available for this ticker.")

        nlp = bundle.get("nlp") or {}
        filings = nlp.get("filing_metadata") or []
        if filings:
            st.markdown("**SEC Filings & NLP Metadata**")
            st.dataframe(pd.DataFrame(filings), width="stretch", hide_index=True)
        else:
            st.info("Ticker not included in Phase 8 12-company SEC text-intelligence subset.")

    with tabs[5]:
        if st.button("Generate Institutional PDF Report"):
            pdf_bytes = generate_research_report_pdf_bytes(bundle)
            st.download_button(
                label=f"Download {selected} Research Report (PDF)",
                data=pdf_bytes,
                file_name=f"{selected}_Equity_Research_Report.pdf",
                mime="application/pdf",
            )


if __name__ == "__main__":
    main()
