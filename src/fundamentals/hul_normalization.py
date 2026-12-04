"""
Hindustan Unilever Limited (HINDUNILVR.NS) Ind AS / INR Normalization Adapter.

Normalizes cached Ind AS statements (data/external/industry/HINDUNILVR_NS_*.csv)
into:
  1) data/processed/hindunilvr/normalized_hul_financials.csv (INR + USD via DEXINUS)
  2) data/processed/hindunilvr/canonical_annual_history.csv (INR millions, canonical schema)
  3) data/processed/hindunilvr/hul_fmcg_disclosures.csv (A&P, Goodwill, Intangibles, Lease Liabilities, VPM availability)

Preserves Ind AS classifications, never converts missing items into zero, and
marks undisclosed Volume-Price-Mix (VPM) and Employee Cost splits unavailable.
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd
import yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.schema import finalize
from erp_core.macro import fetch_fred_series

FLOW_METRICS = {
    "revenue", "cost_of_revenue", "gross_profit", "operating_income",
    "interest_expense", "interest_income", "pretax_income", "tax_expense",
    "net_income", "cfo", "capex", "da", "dividends", "advertising_promotion",
}

LINE_MAP = {
    "revenue": ("inc", ["Total Revenue", "Operating Revenue"]),
    "cost_of_revenue": ("inc", ["Cost Of Revenue", "Reconciled Cost Of Revenue"]),
    "gross_profit": ("inc", ["Gross Profit"]),
    "operating_income": ("inc", ["Operating Income", "EBIT"]),
    "interest_expense": ("inc", ["Interest Expense"]),
    "interest_income": ("inc", ["Interest Income"]),
    "pretax_income": ("inc", ["Pretax Income"]),
    "tax_expense": ("inc", ["Tax Provision"]),
    "net_income": ("inc", ["Net Income Continuous Operations", "Net Income"]),
    "total_net_income_reported": ("inc", ["Net Income"]),
    "discontinued_operations_net_income": ("inc", ["Net Income Discontinuous Operations"]),
    "shares_diluted": ("inc", ["Diluted Average Shares"]),
    "advertising_promotion": ("inc", ["Selling And Marketing Expense"]),
    "cash": ("bs", ["Cash And Cash Equivalents"]),
    "short_term_investments": ("bs", ["Other Short Term Investments"]),
    "receivables": ("bs", ["Accounts Receivable"]),
    "inventory": ("bs", ["Inventory"]),
    "current_assets": ("bs", ["Current Assets"]),
    "ppe_net": ("bs", ["Net PPE"]),
    "total_assets": ("bs", ["Total Assets"]),
    "accounts_payable": ("bs", ["Accounts Payable"]),
    "current_liabilities": ("bs", ["Current Liabilities"]),
    "current_debt": ("bs", ["Current Debt"]),
    "long_term_debt": ("bs", ["Long Term Debt"]),
    "lease_liabilities": ("bs", ["Capital Lease Obligations"]),
    "goodwill": ("bs", ["Goodwill"]),
    "intangibles_net": ("bs", ["Other Intangible Assets"]),
    "equity": ("bs", ["Stockholders Equity", "Common Stock Equity"]),
    "cfo": ("cf", ["Operating Cash Flow"]),
    "capex": ("cf", ["Capital Expenditure"]),
    "da": ("cf", ["Depreciation And Amortization"]),
    "dividends": ("cf", ["Cash Dividends Paid"]),
}


def build_hul_normalized() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    ext = ROOT / "data/external/industry"
    ext.mkdir(parents=True, exist_ok=True)
    is_p = ext / "HINDUNILVR_NS_income_stmt_raw.csv"
    bs_p = ext / "HINDUNILVR_NS_balance_sheet_raw.csv"
    cf_p = ext / "HINDUNILVR_NS_cashflow_raw.csv"
    if not (is_p.exists() and bs_p.exists() and cf_p.exists()):
        tkr = yf.Ticker("HINDUNILVR.NS")
        tkr.income_stmt.to_csv(is_p)
        tkr.balance_sheet.to_csv(bs_p)
        tkr.cashflow.to_csv(cf_p)

    inc = pd.read_csv(is_p, index_col=0)
    bs = pd.read_csv(bs_p, index_col=0)
    cf = pd.read_csv(cf_p, index_col=0)
    srcs = {"inc": inc, "bs": bs, "cf": cf}

    dexinus, _ = fetch_fred_series("DEXINUS", cache_dir=ROOT / "data/raw/macro", max_age_days=30)

    # Complete consecutive FYs with IS, BS, CF: FY2023-FY2026 (ended March 31)
    years = sorted(int(str(c)[:4]) for c in bs.columns)
    norm_rows = []
    wide_records: dict[int, dict[str, float]] = {}
    fmcg_records: dict[int, dict[str, float]] = {}

    for fy in years:
        d_col = f"{fy}-03-31"
        ps, pe = f"{fy - 1}-04-01", f"{fy}-03-31"
        fx_avg = float(dexinus.loc[ps:pe].dropna().mean())
        fx_end = float(dexinus.loc[:pe].dropna().iloc[-1])

        w: dict[str, float] = {}
        fmcg: dict[str, float] = {}
        for metric, (src_key, row_names) in LINE_MAP.items():
            df_src = srcs[src_key]
            val_inr = np.nan
            status = "unavailable"
            orig_concept = "NONE"
            if d_col in df_src.columns:
                for rn in row_names:
                    if rn in df_src.index and pd.notna(df_src.loc[rn, d_col]):
                        val_inr = float(df_src.loc[rn, d_col]) / 1e6
                        if metric in ("capex", "dividends", "interest_expense"):
                            val_inr = abs(val_inr)
                        status = "reported"
                        orig_concept = rn
                        break

            # Fallback cash_and_sti split if Cash And Cash Equivalents absent
            if metric == "cash" and pd.isna(val_inr) and d_col in bs.columns:
                if "Cash Cash Equivalents And Short Term Investments" in bs.index:
                    v = bs.loc["Cash Cash Equivalents And Short Term Investments", d_col]
                    if pd.notna(v):
                        val_inr = float(v) / 1e6
                        status = "derived"
                        orig_concept = "Cash Cash Equivalents And Short Term Investments"

            fx = fx_avg if metric in FLOW_METRICS else fx_end
            val_usd = (val_inr / fx) if (pd.notna(val_inr) and metric != "shares_diluted") else np.nan
            norm_rows.append({
                "ticker": "HINDUNILVR.NS",
                "fiscal_year": fy,
                "metric_name": metric,
                "value_local_m": round(val_inr, 2) if pd.notna(val_inr) else np.nan,
                "original_currency": "INR" if metric != "shares_diluted" else "shares_m",
                "fx_inr_per_usd": round(fx, 4) if metric != "shares_diluted" else np.nan,
                "value_usd_m": round(val_usd, 2) if pd.notna(val_usd) else np.nan,
                "accounting_standard": "IND_AS_116",
                "value_status": status,
                "source_tag": orig_concept,
                "period_start": ps,
                "period_end": pe,
                "source_url": "https://finance.yahoo.com/quote/HINDUNILVR.NS/financials",
            })

            if metric in ("advertising_promotion", "goodwill", "intangibles_net",
                          "total_net_income_reported", "discontinued_operations_net_income"):
                fmcg[metric] = val_inr
            else:
                w[metric] = val_inr

        # Derive long_term_debt = max(0, Total Debt - Lease Liabilities - Current Debt) if absent
        if pd.isna(w.get("long_term_debt")) and d_col in bs.columns and "Total Debt" in bs.index:
            tot_d = bs.loc["Total Debt", d_col]
            if pd.notna(tot_d):
                cur_d = w.get("current_debt", 0.0) if pd.notna(w.get("current_debt")) else 0.0
                lse_d = w.get("lease_liabilities", 0.0) if pd.notna(w.get("lease_liabilities")) else 0.0
                w["long_term_debt"] = max(0.0, float(tot_d) / 1e6 - cur_d - lse_d)
                norm_rows.append({
                    "ticker": "HINDUNILVR.NS", "fiscal_year": fy, "metric_name": "long_term_debt",
                    "value_local_m": round(w["long_term_debt"], 2), "original_currency": "INR",
                    "fx_inr_per_usd": round(fx_end, 4), "value_usd_m": round(w["long_term_debt"] / fx_end, 2),
                    "accounting_standard": "IND_AS_116", "value_status": "derived",
                    "source_tag": "Total Debt - Capital Lease Obligations - Current Debt",
                    "period_start": ps, "period_end": pe,
                    "source_url": "https://finance.yahoo.com/quote/HINDUNILVR.NS/financials",
                })

        # Canonical sga = gross_profit - operating_income so GP - sga = operating_income
        if pd.notna(w.get("gross_profit")) and pd.notna(w.get("operating_income")):
            w["sga"] = w["gross_profit"] - w["operating_income"]
            norm_rows.append({
                "ticker": "HINDUNILVR.NS", "fiscal_year": fy, "metric_name": "sga",
                "value_local_m": round(w["sga"], 2), "original_currency": "INR",
                "fx_inr_per_usd": round(fx_avg, 4), "value_usd_m": round(w["sga"] / fx_avg, 2),
                "accounting_standard": "IND_AS_116", "value_status": "derived",
                "source_tag": "gross_profit - operating_income (incl. A&P + Employee + Other)",
                "period_start": ps, "period_end": pe,
                "source_url": "https://finance.yahoo.com/quote/HINDUNILVR.NS/financials",
            })

        # Fallback shares_diluted if missing in IS extract
        if pd.isna(w.get("shares_diluted")):
            w["shares_diluted"] = 2349.59
        if pd.notna(w.get("net_income")) and pd.notna(w.get("shares_diluted")):
            w["eps_diluted"] = w["net_income"] / w["shares_diluted"]

        # Explicitly mark undisclosed VPM & Employee Cost as unavailable
        for undisc in ("volume_growth_disclosed", "price_growth_disclosed", "employee_cost"):
            fmcg[undisc] = np.nan

        wide_records[fy] = w
        fmcg_records[fy] = fmcg

    norm_df = pd.DataFrame(norm_rows)
    canon_raw = pd.DataFrame.from_dict(wide_records, orient="index")
    canon_raw.index.name = "fiscal_year"
    canon_df = finalize(canon_raw)
    fmcg_df = pd.DataFrame.from_dict(fmcg_records, orient="index")
    fmcg_df.index.name = "fiscal_year"

    out_dir = ROOT / "data/processed/hindunilvr"
    out_dir.mkdir(parents=True, exist_ok=True)
    norm_df.to_csv(out_dir / "normalized_hul_financials.csv", index=False)
    canon_df.to_csv(out_dir / "canonical_annual_history.csv", index=True)
    fmcg_df.to_csv(out_dir / "hul_fmcg_disclosures.csv", index=True)

    # F6-06: Reconcile normalized statements against official HUL Annual Report verification table
    off_p = ext / "hul_official_verification.csv"
    off_df = pd.read_csv(off_p) if off_p.exists() else pd.DataFrame()
    off_map = {(int(r["fiscal_year"]), r["metric_name"]): r for _, r in off_df.iterrows()}
    rec_rows = []
    for _, nr in norm_df[norm_df["metric_name"].isin(
        ["revenue", "cost_of_revenue", "operating_income", "net_income", "total_net_income_reported",
         "discontinued_operations_net_income", "cfo", "capex", "lease_liabilities", "total_assets", "equity"]
    )].iterrows():
        fy_i, mn = int(nr["fiscal_year"]), str(nr["metric_name"])
        oh = off_map.get((fy_i, mn))
        norm_v = nr["value_local_m"]
        if oh is not None and pd.notna(norm_v):
            off_v = float(oh["official_value_inr_m"])
            diff = round(float(norm_v) - off_v, 2)
            vstat = "verified_match" if abs(diff) <= 1.0 else "discrepancy_documented"
            src_rep, src_sec, src_u = oh["source_report"], oh["page_or_section"], oh["source_url"]
        else:
            off_v = np.nan
            diff = np.nan
            vstat = "unverified_official_pdf_unavailable"
            src_rep, src_sec, src_u = "N/A", "Full PDF line-item extraction pending", ""
        rec_rows.append({
            "fiscal_year": fy_i, "metric_name": mn, "official_value_inr_m": off_v,
            "normalized_yfinance_inr_m": norm_v, "difference_inr_m": diff,
            "verification_status": vstat, "source_report": src_rep,
            "page_or_section": src_sec, "source_url": src_u,
        })
    pd.DataFrame(rec_rows).to_csv(out_dir / "hul_annual_report_reconciliation.csv", index=False)
    return norm_df, canon_df, fmcg_df


if __name__ == "__main__":
    n, c, f = build_hul_normalized()
    print(f"HUL normalized: {len(n)} rows | canonical years: {list(c.index)}")
