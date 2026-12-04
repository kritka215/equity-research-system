"""
Cross-Company Validation & Comparative Analysis: Nike (NKE) vs Adidas (ADS.DE).

Reads isolated outputs from data/processed/nke/ and data/processed/ads/
and produces data/processed/cross_company/nke_vs_ads_comparison.csv and
cross_company_validation_report.md, explicitly flagging accounting-basis
(US GAAP ASC 842 vs IFRS 16), currency (USD vs EUR), and fiscal year-end
(May 31 vs Dec 31) differences.
"""
from __future__ import annotations

from pathlib import Path
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]


def main() -> None:
    out_dir = ROOT / "data/processed/cross_company"
    out_dir.mkdir(parents=True, exist_ok=True)

    nke_cfg = yaml.safe_load((ROOT / "config/NKE.yaml").read_text(encoding="utf-8"))
    ads_cfg = yaml.safe_load((ROOT / "config/ADS.yaml").read_text(encoding="utf-8"))

    nke_dir = ROOT / "data/processed/nke"
    ads_dir = ROOT / "data/processed/ads"

    nke_rat = pd.read_csv(nke_dir / "performance_ratios.csv", index_col=0).loc[2025]
    ads_rat = pd.read_csv(ads_dir / "performance_ratios.csv", index_col=0).loc[2025]
    nke_wc = pd.read_csv(nke_dir / "performance_working_capital.csv", index_col=0).loc[2025]
    ads_wc = pd.read_csv(ads_dir / "performance_working_capital.csv", index_col=0).loc[2025]
    nke_gr = pd.read_csv(nke_dir / "performance_growth.csv", index_col=0).loc[2025]
    ads_gr = pd.read_csv(ads_dir / "performance_growth.csv", index_col=0).loc[2025]
    nke_cfq = pd.read_csv(nke_dir / "performance_cash_flow_quality.csv", index_col=0).loc[2025]
    ads_cfq = pd.read_csv(ads_dir / "performance_cash_flow_quality.csv", index_col=0).loc[2025]
    nke_der = pd.read_csv(nke_dir / "performance_derived.csv", index_col=0).loc[2025]
    ads_der = pd.read_csv(ads_dir / "performance_derived.csv", index_col=0).loc[2025]
    ads_cf_raw = pd.read_csv(ROOT / "data/external/industry/ADS_DE_cashflow_raw.csv", index_col=0)
    ads_int_paid_m = abs(float(ads_cf_raw.loc["Interest Paid Cff", "2025-12-31"])) / 1e6

    nke_ebitda = float(nke_der["ebitda"])
    nke_nd_incl_leases = float(nke_der["fin_debt"] + nke_der["lease_liabilities"] - nke_der["cash_and_sti"])
    ads_ebitda = float(ads_der["ebitda"])
    ads_nd_ex_leases = float(ads_der["fin_debt"] - ads_der["cash_and_sti"])
    ads_fcf_int_adj = float(ads_der["fcf"]) - ads_int_paid_m
    ads_fcf_int_adj_margin = ads_fcf_int_adj / float(ads_der["revenue"])

    nke_dcf = pd.read_csv(nke_dir / "valuation/dcf_summary.csv").iloc[0]
    ads_dcf_df = pd.read_csv(ads_dir / "valuation/dcf_summary.csv")
    ads_dcf = ads_dcf_df.iloc[0]
    ads_dcf_diag = ads_dcf_df[ads_dcf_df["methodology"].str.contains("Method A Diagnostic Gordon")].iloc[0]
    nke_risk = pd.read_csv(nke_dir / "market_intelligence/risk_metrics.csv")
    nke_r = nke_risk[(nke_risk["window"] == "Full (2014-2026)") & (nke_risk["ticker"] == "NKE")].iloc[0]
    ads_risk = pd.read_csv(ads_dir / "market_intelligence/risk_metrics.csv")
    ads_r = ads_risk[ads_risk["ticker"] == "ADS.DE"].iloc[0]

    rows = [
        {"metric": "Accounting Standard", "nke_value": nke_cfg["accounting"], "ads_value": ads_cfg["accounting"], "comparability_note": "US GAAP expenses operating rent in EBIT; IFRS 16 capitalizes leases"},
        {"metric": "Reporting Currency", "nke_value": nke_cfg["currency"], "ads_value": ads_cfg["currency"], "comparability_note": "Local currency preserved; DCF & WACC matched to local currency"},
        {"metric": "Fiscal Year-End (FY2025)", "nke_value": "2025-05-31", "ads_value": "2025-12-31", "comparability_note": "7-month asynchronous fiscal calendar offset"},
        {"metric": "FY2025 Revenue Growth", "nke_value": round(float(nke_gr["revenue_yoy"]), 4), "ads_value": round(float(ads_gr["revenue_yoy"]), 4), "comparability_note": "Comparable YoY local-currency growth"},
        {"metric": "FY2025 Gross Margin", "nke_value": round(float(nke_rat["gross_margin"]), 4), "ads_value": round(float(ads_rat["gross_margin"]), 4), "comparability_note": "Directly comparable"},
        {"metric": "FY2025 EBIT Margin", "nke_value": round(float(nke_rat["ebit_margin"]), 4), "ads_value": round(float(ads_rat["ebit_margin"]), 4), "comparability_note": "IFRS 16 excludes lease interest from EBIT (~small lift vs GAAP)"},
        {"metric": "FY2025 EBITDA Margin (Reported)", "nke_value": round(float(nke_rat["ebitda_margin"]), 4), "ads_value": round(float(ads_rat["ebitda_margin"]), 4), "comparability_note": "NOT directly comparable (IFRS 16 adds back ROU depreciation)"},
        {"metric": "FY2025 Net Margin", "nke_value": round(float(nke_rat["net_margin"]), 4), "ads_value": round(float(ads_rat["net_margin"]), 4), "comparability_note": "Comparable bottom-line margin"},
        {"metric": "FY2025 ROIC", "nke_value": round(float(nke_rat["roic"]), 4), "ads_value": round(float(ads_rat["roic"]), 4), "comparability_note": "ADS includes capitalized leases in invested capital"},
        {"metric": "FY2025 ROE", "nke_value": round(float(nke_rat["roe"]), 4), "ads_value": round(float(ads_rat["roe"]), 4), "comparability_note": "Comparable"},
        {"metric": "FY2025 DIO (Days)", "nke_value": round(float(nke_wc["dio"]), 1), "ads_value": round(float(ads_wc["dio"]), 1), "comparability_note": "Comparable inventory efficiency metric"},
        {"metric": "FY2025 DSO (Days)", "nke_value": round(float(nke_wc["dso"]), 1), "ads_value": round(float(ads_wc["dso"]), 1), "comparability_note": "Comparable"},
        {"metric": "FY2025 DPO (Days)", "nke_value": round(float(nke_wc["dpo"]), 1), "ads_value": round(float(ads_wc["dpo"]), 1), "comparability_note": "Comparable"},
        {"metric": "FY2025 Cash Conversion Cycle (Days)", "nke_value": round(float(nke_wc["ccc"]), 1), "ads_value": round(float(ads_wc["ccc"]), 1), "comparability_note": "Comparable"},
        {"metric": "FY2025 Financial Debt (ex-Leases)", "nke_value": f"${float(nke_der['fin_debt']):,.1f}M", "ads_value": f"€{float(ads_der['fin_debt']):,.1f}M", "comparability_note": "Pure financial debt excluding lease liabilities"},
        {"metric": "FY2025 Lease Liabilities", "nke_value": f"${float(nke_der['lease_liabilities']):,.1f}M", "ads_value": f"€{float(ads_der['lease_liabilities']):,.1f}M", "comparability_note": "NKE ASC 842 operating leases; ADS IFRS 16 (€603M current + €2,310M non-current)"},
        {"metric": "FY2025 Total Debt (incl. Leases)", "nke_value": f"${float(nke_der['fin_debt'] + nke_der['lease_liabilities']):,.1f}M (harmonized)", "ads_value": f"€{float(ads_der['total_debt']):,.1f}M (reported)", "comparability_note": "Harmonized total debt including lease obligations"},
        {"metric": "FY2025 Net Debt (Reported Basis)", "nke_value": f"${float(nke_der['net_debt']):,.1f}M", "ads_value": f"€{float(ads_der['net_debt']):,.1f}M", "comparability_note": "NKE excludes ASC 842 leases; ADS includes €2,913M IFRS 16 leases (net of €1,520M cash+STI)"},
        {"metric": "FY2025 Net Debt (incl. Leases, Harmonized)", "nke_value": f"${nke_nd_incl_leases:,.1f}M", "ads_value": f"€{float(ads_der['net_debt']):,.1f}M", "comparability_note": "Both companies include lease liabilities net of cash+STI"},
        {"metric": "FY2025 Net Debt / EBITDA (Reported)", "nke_value": round(float(nke_rat["net_debt_to_ebitda"]), 2), "ads_value": round(float(ads_rat["net_debt_to_ebitda"]), 2), "comparability_note": "NOT directly comparable (ADS includes leases in debt & ROU D&A in EBITDA)"},
        {"metric": "FY2025 Net Debt (incl. Leases) / Reported EBITDA", "nke_value": round(nke_nd_incl_leases / nke_ebitda, 2), "ads_value": round(float(ads_rat["net_debt_to_ebitda"]), 2), "comparability_note": "Harmonized numerator (incl. leases); EBITDA denominator still reflects GAAP vs IFRS 16"},
        {"metric": "FY2025 Financial Net Debt (ex-Leases) / Reported EBITDA", "nke_value": round(float(nke_rat["net_debt_to_ebitda"]), 2), "ads_value": round(ads_nd_ex_leases / ads_ebitda, 2), "comparability_note": "Ex-lease net debt (€1,123M for ADS); ADS EBITDA still includes ROU D&A add-back"},
        {"metric": "FY2025 CapEx / D&A", "nke_value": round(float(nke_cfq["capex_to_da"]), 4), "ads_value": round(float(ads_cfq["capex_to_da"]), 4), "comparability_note": "NOT directly comparable (ADS D&A includes IFRS 16 ROU depreciation)"},
        {"metric": "FY2025 FCF Margin (Reported)", "nke_value": round(float(nke_cfq["fcf_margin"]), 4), "ads_value": round(float(ads_cfq["fcf_margin"]), 4), "comparability_note": "NOT directly comparable (ADS IFRS 16 places €220M interest paid & lease principal in CFF)"},
        {"metric": "FY2025 FCF Margin (Interest-Paid-Adjusted Proxy)", "nke_value": round(float(nke_cfq["fcf_margin"]), 4), "ads_value": round(ads_fcf_int_adj_margin, 4), "comparability_note": "Deducts €220M Interest Paid Cff from ADS CFO (€54M adj. FCF); lease principal in CFF (-€500M total debt repaid) still excluded"},
        {"metric": "WACC (Local Currency)", "nke_value": round(float(nke_dcf["wacc"]), 4), "ads_value": round(float(ads_dcf["wacc"]), 4), "comparability_note": "NKE USD (Rf 5.04%); ADS EUR (Bund 3.42%)"},
        {"metric": "Base DCF Implied Value / Share", "nke_value": f"${float(nke_dcf['value_per_share']):.2f}", "ads_value": f"€{float(ads_dcf['value_per_share_eur']):.2f} (PROVISIONAL unadjusted) / €{float(ads_dcf_diag['value_per_share_eur']):.2f} (PROVISIONAL Method A diag.)", "comparability_note": "Local currency per share; ADS DCF is PROVISIONAL pending Annual Report Lease Note disclosures"},
        {"metric": "Market Price (as_of 2026-11-20)", "nke_value": f"${float(nke_dcf['market_price']):.2f}", "ads_value": f"€{float(ads_dcf['market_price_eur']):.2f}", "comparability_note": "NYSE (USD) vs XETRA (EUR)"},
        {"metric": "2014-2026 Ann. Volatility", "nke_value": round(float(nke_r["ann_vol"]), 4), "ads_value": round(float(ads_r["ann_vol"]), 4), "comparability_note": "Comparable"},
        {"metric": "2014-2026 Max Drawdown", "nke_value": round(float(nke_r["max_drawdown"]), 4), "ads_value": round(float(ads_r["max_drawdown"]), 4), "comparability_note": "Comparable"},
    ]

    comp_df = pd.DataFrame(rows)
    comp_df.to_csv(out_dir / "nke_vs_ads_comparison.csv", index=False)

    md_lines = [
        "# CROSS-COMPANY VALIDATION REPORT: NIKE (NKE) vs ADIDAS (ADS.DE)",
        "",
        "**As-Of Date:** 2026-11-20 | **Purpose:** Phase 5 Multi-Company Portability Proof",
        "",
        "Both companies were executed independently through the shared `erp_core` engines using separate YAML configs (`config/NKE.yaml`, `config/ADS.yaml`) and isolated output directories (`data/processed/nke/`, `data/processed/ads/`).",
        "",
        "| Metric | Nike (NKE) | Adidas (ADS.DE) | Comparability Note |",
        "|---|---|---|---|",
    ]
    for _, r in comp_df.iterrows():
        md_lines.append(f"| {r['metric']} | {r['nke_value']} | {r['ads_value']} | {r['comparability_note']} |")

    (out_dir / "cross_company_validation_report.md").write_text("\n".join(md_lines), encoding="utf-8")
    print(f"Cross-company validation complete -> {out_dir}")


if __name__ == "__main__":
    main()
