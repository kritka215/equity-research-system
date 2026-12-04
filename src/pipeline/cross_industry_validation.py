"""
Cross-Industry Validation Framework:
  Nike (NKE) vs Adidas (ADS.DE) vs Microsoft (MSFT) vs Hindustan Unilever (HINDUNILVR.NS).

Demonstrates normalization across 3 business models (Apparel/Footwear,
Technology/Software, Consumer Staples/FMCG), 3 accounting standards (US GAAP,
IFRS 16, Ind AS 116), 3 currencies (USD, EUR, INR), and 4 fiscal year-ends
(May 31, Dec 31, Jun 30, Mar 31), explicitly flagging non-comparable metrics.
"""
from __future__ import annotations

from pathlib import Path
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    out_dir = ROOT / "data/processed/cross_industry"
    out_dir.mkdir(parents=True, exist_ok=True)

    nke_cfg = yaml.safe_load((ROOT / "config/NKE.yaml").read_text(encoding="utf-8"))
    ads_cfg = yaml.safe_load((ROOT / "config/ADS.yaml").read_text(encoding="utf-8"))
    msft_cfg = yaml.safe_load((ROOT / "config/MSFT.yaml").read_text(encoding="utf-8"))
    hul_cfg = yaml.safe_load((ROOT / "config/HINDUNILVR.yaml").read_text(encoding="utf-8"))

    def _load(slug: str, fy: int) -> dict:
        d = ROOT / f"data/processed/{slug}"
        rat = pd.read_csv(d / "performance_ratios.csv", index_col=0).loc[fy]
        wc = pd.read_csv(d / "performance_working_capital.csv", index_col=0).loc[fy]
        gr = pd.read_csv(d / "performance_growth.csv", index_col=0).loc[fy]
        cfq = pd.read_csv(d / "performance_cash_flow_quality.csv", index_col=0).loc[fy]
        der = pd.read_csv(d / "performance_derived.csv", index_col=0).loc[fy]
        dcf = pd.read_csv(d / "valuation/dcf_summary.csv")
        return dict(rat=rat, wc=wc, gr=gr, cfq=cfq, der=der, dcf=dcf)

    nke = _load("nke", 2025)
    ads = _load("ads", 2025)
    msft = _load("msft", 2026)
    hul = _load("hindunilvr", 2026)
    msft_tech = pd.read_csv(ROOT / "data/processed/msft/tech_economics.csv", index_col=0).loc[2026]
    hul_fmcg = pd.read_csv(ROOT / "data/processed/hindunilvr/fmcg_economics.csv", index_col=0).loc[2026]

    ads_diag = ads["dcf"][ads["dcf"]["methodology"].str.contains("Method A Diagnostic Gordon")].iloc[0]

    rows = [
        {"dimension": "Metadata", "metric": "Business Model", "nke": "Apparel & Footwear", "ads": "Apparel & Footwear", "msft": msft_cfg["business_model"], "hul": hul_cfg["business_model"], "comparability_note": "3 distinct business-model archetypes"},
        {"dimension": "Metadata", "metric": "Accounting Standard", "nke": nke_cfg["accounting"], "ads": ads_cfg["accounting"], "msft": msft_cfg["accounting"], "hul": hul_cfg["accounting"], "comparability_note": "US GAAP expenses op. leases; IFRS 16 / Ind AS 116 capitalize leases"},
        {"dimension": "Metadata", "metric": "Reporting Currency", "nke": "USD", "ads": "EUR", "msft": "USD", "hul": "INR", "comparability_note": "Local currency preserved; WACC/DCF matched to local currency"},
        {"dimension": "Metadata", "metric": "Latest Analyzed Fiscal Year-End", "nke": "FY2025 (2025-05-31)", "ads": "FY2025 (2025-12-31)", "msft": "FY2026 (2026-06-30)", "hul": "FY2026 (2026-03-31)", "comparability_note": "Asynchronous fiscal calendars (up to 13 months apart)"},
        {"dimension": "Growth", "metric": "Revenue Growth (YoY Local)", "nke": f"{float(nke['gr']['revenue_yoy']):.2%}", "ads": f"{float(ads['gr']['revenue_yoy']):.2%}", "msft": f"{float(msft['gr']['revenue_yoy']):.2%}", "hul": f"{float(hul['gr']['revenue_yoy']):.2%}", "comparability_note": "Local-currency YoY growth"},
        {"dimension": "Profitability", "metric": "Gross Margin", "nke": f"{float(nke['rat']['gross_margin']):.2%}", "ads": f"{float(ads['rat']['gross_margin']):.2%}", "msft": f"{float(msft['rat']['gross_margin']):.2%}", "hul": f"{float(hul['rat']['gross_margin']):.2%}", "comparability_note": "Reflects software vs branded apparel vs FMCG cost structures"},
        {"dimension": "Profitability", "metric": "EBIT / Operating Margin", "nke": f"{float(nke['rat']['ebit_margin']):.2%}", "ads": f"{float(ads['rat']['ebit_margin']):.2%}", "msft": f"{float(msft['rat']['ebit_margin']):.2%}", "hul": f"{float(hul['rat']['ebit_margin']):.2%}", "comparability_note": "IFRS 16 / Ind AS 116 exclude lease interest from EBIT"},
        {"dimension": "Profitability", "metric": "EBITDA Margin (Reported)", "nke": f"{float(nke['rat']['ebitda_margin']):.2%}", "ads": f"{float(ads['rat']['ebitda_margin']):.2%}", "msft": f"{float(msft['rat']['ebitda_margin']):.2%}", "hul": f"{float(hul['rat']['ebitda_margin']):.2%}", "comparability_note": "NOT directly comparable (IFRS/Ind AS add back ROU D&A)"},
        {"dimension": "Capital Efficiency", "metric": "ROIC", "nke": f"{float(nke['rat']['roic']):.2%}", "ads": f"{float(ads['rat']['roic']):.2%}", "msft": f"{float(msft['rat']['roic']):.2%}", "hul": f"{float(hul['rat']['roic']):.2%}", "comparability_note": "HUL/ADS include leases & goodwill/intangibles; MSFT excludes R&D asset"},
        {"dimension": "Capital Efficiency", "metric": "ROE", "nke": f"{float(nke['rat']['roe']):.2%}", "ads": f"{float(ads['rat']['roe']):.2%}", "msft": f"{float(msft['rat']['roe']):.2%}", "hul": f"{float(hul['rat']['roe']):.2%}", "comparability_note": "HUL FY26 ROE elevated by non-operating/exceptional items in NI"},
        {"dimension": "Working Capital", "metric": "Inventory Days (DIO)", "nke": f"{float(nke['wc']['dio']):.1f}d", "ads": f"{float(ads['wc']['dio']):.1f}d", "msft": f"{float(msft['wc']['dio']):.1f}d", "hul": f"{float(hul['wc']['dio']):.1f}d", "comparability_note": "Software (4.8d) vs FMCG (53.2d) vs Apparel (103-177d)"},
        {"dimension": "Working Capital", "metric": "Cash Conversion Cycle (CCC)", "nke": f"{float(nke['wc']['ccc']):.1f}d", "ads": f"{float(ads['wc']['ccc']):.1f}d", "msft": f"{float(msft['wc']['ccc']):.1f}d", "hul": f"{float(hul['wc']['ccc']):.1f}d", "comparability_note": "HUL negative CCC (-75.6d) reflects FMCG supplier credit power"},
        {"dimension": "Cash Flow", "metric": "CapEx / Revenue", "nke": f"{float(nke['der']['capex']) / float(nke['der']['revenue']):.2%}", "ads": f"{float(ads['der']['capex']) / float(ads['der']['revenue']):.2%}", "msft": f"{float(msft_tech['capex_pct_revenue']):.2%}", "hul": f"{float(hul_fmcg['capex_pct_revenue']):.2%}", "comparability_note": "MSFT 34.9% reflects AI/cloud datacenter CapEx cycle"},
        {"dimension": "Cash Flow", "metric": "FCF Margin (Reported)", "nke": f"{float(nke['cfq']['fcf_margin']):.2%}", "ads": f"{float(ads['cfq']['fcf_margin']):.2%}", "msft": f"{float(msft_tech['fcf_margin']):.2%}", "hul": f"{float(hul_fmcg['fcf_margin']):.2%}", "comparability_note": "NOT directly comparable (ADS/HUL interest/lease CFF; MSFT SBC 3.74%)"},
        {"dimension": "Cash Flow", "metric": "CFO / Net Income (Cash Conversion)", "nke": f"{float(nke['cfq']['cfo_to_net_income']):.2f}x", "ads": f"{float(ads['cfq']['cfo_to_net_income']):.2f}x", "msft": f"{float(msft_tech['cfo_to_net_income']):.2f}x", "hul": f"{float(hul_fmcg['cfo_to_net_income']):.2f}x", "comparability_note": "ADS 0.56x due to WC outflow; HUL 0.73x due to FY26 exceptional NI"},
        {"dimension": "Valuation", "metric": "WACC (Local Currency)", "nke": f"{float(nke['dcf'].iloc[0]['wacc']):.2%}", "ads": f"{float(ads['dcf'].iloc[0]['wacc']):.2%}", "msft": f"{float(msft['dcf'].iloc[0]['wacc']):.2%}", "hul": f"{float(hul['dcf'].iloc[0]['wacc']):.2%}", "comparability_note": "USD (4.92-5.04% Rf) vs EUR (3.42% Rf) vs INR (7.38% Rf)"},
        {"dimension": "Valuation", "metric": "Base Gordon DCF / Share (Local)", "nke": f"${float(nke['dcf'].iloc[0]['value_per_share']):.2f}", "ads": f"€{float(ads['dcf'].iloc[0]['value_per_share_eur']):.2f} (PROV) / €{float(ads_diag['value_per_share_eur']):.2f} (Diag)", "msft": f"${float(msft['dcf'].iloc[0]['value_per_share_usd']):.2f}", "hul": f"₹{float(hul['dcf'].iloc[0]['value_per_share_inr']):,.2f} (PROV)", "comparability_note": "ADS & HUL DCF marked PROVISIONAL"},
        {"dimension": "Valuation", "metric": "Market Price (as_of 2026-11-20)", "nke": f"${float(nke['dcf'].iloc[0]['market_price']):.2f}", "ads": f"€{float(ads['dcf'].iloc[0]['market_price_eur']):.2f}", "msft": f"${float(msft['dcf'].iloc[0]['market_price_usd']):.2f}", "hul": f"₹{float(hul['dcf'].iloc[0]['market_price_inr']):,.2f}", "comparability_note": "NYSE / XETRA / NASDAQ / NSE"},
    ]

    comp_df = pd.DataFrame(rows)
    comp_df.to_csv(out_dir / "cross_industry_comparison.csv", index=False)

    md_lines = [
        "# CROSS-INDUSTRY VALIDATION REPORT: NKE vs ADS.DE vs MSFT vs HINDUNILVR.NS",
        "",
        "**As-Of Date:** 2026-11-20 | **Phase:** Phase 6 Cross-Industry Generalization",
        "",
        "| Dimension | Metric | Nike (NKE) | Adidas (ADS.DE) | Microsoft (MSFT) | HUL (HINDUNILVR.NS) | Comparability Note |",
        "|---|---|---|---|---|---|---|",
    ]
    for _, r in comp_df.iterrows():
        md_lines.append(f"| {r['dimension']} | {r['metric']} | {r['nke']} | {r['ads']} | {r['msft']} | {r['hul']} | {r['comparability_note']} |")
    (out_dir / "cross_industry_validation_report.md").write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Cross-industry validation complete -> {out_dir}")


if __name__ == "__main__":
    main()
