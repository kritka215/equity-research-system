"""
Adidas (ADS.DE) IFRS / EUR Ingestion & Normalization Adapter.

Normalizes cached Adidas Annual Report & yfinance IFRS statements into:
  1) data/processed/ads/normalized_ads_financials.csv (full provenance: local EUR + translated USD)
  2) data/processed/ads/canonical_annual_history.csv (EUR millions, canonical schema for erp_core)

Preserves reported IFRS figures, distinguishes derived vs reported vs unavailable,
and never silently converts missing concepts into zero.
"""
from __future__ import annotations

import sys
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.schema import finalize
from erp_core.macro import fetch_fred_series

FLOW_METRICS = {
    "revenue", "cost_of_revenue", "gross_profit", "sga", "operating_income",
    "interest_expense", "interest_income", "pretax_income", "tax_expense",
    "net_income", "cfo", "capex", "da", "dividends", "buybacks",
}

LINE_MAP = {
    "revenue": ("inc", ["Total Revenue"]),
    "cost_of_revenue": ("inc", ["Cost Of Revenue", "Reconciled Cost Of Revenue"]),
    "gross_profit": ("inc", ["Gross Profit"]),
    "sga": ("inc", ["Selling General And Administration"]),
    "operating_income": ("inc", ["Operating Income", "EBIT"]),
    "interest_expense": ("inc", ["Interest Expense"]),
    "interest_income": ("inc", ["Interest Income"]),
    "pretax_income": ("inc", ["Pretax Income"]),
    "tax_expense": ("inc", ["Tax Provision"]),
    "net_income": ("inc", ["Net Income"]),
    "shares_diluted": ("inc", ["Diluted Average Shares"]),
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
    "equity": ("bs", ["Stockholders Equity", "Common Stock Equity"]),
    "cfo": ("cf", ["Operating Cash Flow"]),
    "capex": ("cf", ["Capital Expenditure"]),
    "da": ("cf", ["Depreciation And Amortization"]),
    "dividends": ("cf", ["Cash Dividends Paid"]),
    "buybacks": ("cf", ["Repurchase Of Capital Stock"]),
}


def build_ads_normalized() -> tuple[pd.DataFrame, pd.DataFrame]:
    ext = ROOT / "data/external/industry"
    out_dir = ROOT / "data/processed/ads"
    out_dir.mkdir(parents=True, exist_ok=True)

    inc = pd.read_csv(ext / "ADS_DE_income_stmt_raw.csv", index_col=0)
    bs = pd.read_csv(ext / "ADS_DE_balance_sheet_raw.csv", index_col=0)
    cf = pd.read_csv(ext / "ADS_DE_cashflow_raw.csv", index_col=0)
    srcs = {"inc": inc, "bs": bs, "cf": cf}

    off_path = ext / "ifrs_official_verification.csv"
    off_df = pd.read_csv(off_path) if off_path.exists() else pd.DataFrame()
    off_map = {
        (r["ticker"], int(r["fiscal_year"]), r["metric_name"]): r
        for _, r in off_df.iterrows() if r["ticker"] == "ADS.DE"
    }

    dexuseu, _ = fetch_fred_series("DEXUSEU", cache_dir=ROOT / "data/raw/macro", max_age_days=30)

    # Complete consecutive fiscal years available across IS, BS, CF: 2022-2025
    years = sorted(int(c[:4]) for c in inc.columns)
    norm_rows = []
    wide_records = {}

    for fy in years:
        d_col = f"{fy}-12-31"
        ps, pe = f"{fy}-01-01", f"{fy}-12-31"
        fx_avg = float(dexuseu.loc[ps:pe].dropna().mean())
        fx_end = float(dexuseu.loc[:pe].dropna().iloc[-1])

        wide_row: dict[str, float] = {}
        for metric, (src_key, row_names) in LINE_MAP.items():
            off_hit = off_map.get(("ADS.DE", fy, metric))
            val_eur = np.nan
            status = "unavailable"
            method = "Absent in cached statement"
            orig_concept = "NONE"
            src_ref = f"yfinance_ADS_DE_{fy}"
            src_url = "https://finance.yahoo.com/quote/ADS.DE/financials"

            if off_hit is not None:
                val_eur = float(off_hit["value_local_m"])
                status = "reported"
                method = f"Official Annual Report ({off_hit['source_report']})"
                orig_concept = str(off_hit["note_or_section"])
                src_ref = str(off_hit["source_report"])
                src_url = str(off_hit["source_url"])
            else:
                df_src = srcs[src_key]
                if d_col in df_src.columns:
                    for rn in row_names:
                        if rn in df_src.index and pd.notna(df_src.loc[rn, d_col]):
                            val_eur = float(df_src.loc[rn, d_col]) / 1e6
                            if metric in ("capex", "dividends", "buybacks", "interest_expense"):
                                val_eur = abs(val_eur)
                            status = "reported"
                            method = "Secondary yfinance IFRS extract"
                            orig_concept = rn
                            break

            fx_mult = 1.0 if metric == "shares_diluted" else (fx_avg if metric in FLOW_METRICS else fx_end)
            val_usd = val_eur * fx_mult if np.isfinite(val_eur) else np.nan
            wide_row[metric] = val_eur
            norm_rows.append({
                "ticker": "ADS.DE",
                "fiscal_year": fy,
                "period_start": ps,
                "period_end": pe,
                "accounting_standard": "IFRS_16",
                "original_currency": "EUR" if metric != "shares_diluted" else "shares",
                "original_concept": orig_concept,
                "normalized_concept": metric,
                "value_local_m": round(val_eur, 3) if np.isfinite(val_eur) else np.nan,
                "fx_rate_to_usd": round(fx_mult, 6),
                "value_usd_m": round(val_usd, 3) if np.isfinite(val_usd) else np.nan,
                "value_status": status,
                "transformation_method": method,
                "source_ref": src_ref,
                "source_url": src_url,
            })

        # Derive eps_diluted = net_income / shares_diluted (yfinance Diluted EPS was 0.0)
        ni = wide_row.get("net_income", np.nan)
        sh = wide_row.get("shares_diluted", np.nan)
        eps = float(ni / sh) if (np.isfinite(ni) and np.isfinite(sh) and sh > 0) else np.nan
        wide_row["eps_diluted"] = eps
        norm_rows.append({
            "ticker": "ADS.DE", "fiscal_year": fy, "period_start": ps, "period_end": pe,
            "accounting_standard": "IFRS_16", "original_currency": "EUR/share",
            "original_concept": "DERIVED", "normalized_concept": "eps_diluted",
            "value_local_m": round(eps, 4) if np.isfinite(eps) else np.nan,
            "fx_rate_to_usd": round(fx_avg, 6),
            "value_usd_m": round(eps * fx_avg, 4) if np.isfinite(eps) else np.nan,
            "value_status": "derived", "transformation_method": "net_income / shares_diluted",
            "source_ref": "DERIVED", "source_url": "https://www.adidas-group.com/en/investors/financial-reports/",
        })
        wide_records[fy] = wide_row

    norm_df = pd.DataFrame(norm_rows)
    norm_df.to_csv(out_dir / "normalized_ads_financials.csv", index=False)

    canon = finalize(pd.DataFrame.from_dict(wide_records, orient="index"), verbose=True)
    canon.index.name = "fiscal_year"
    canon.to_csv(out_dir / "canonical_annual_history.csv", index=True)
    return norm_df, canon


if __name__ == "__main__":
    n_df, c_df = build_ads_normalized()
    print(f"Adidas normalized rows: {len(n_df)} | Canonical FYs: {list(c_df.index)} (EUR millions)")
    print(c_df[["revenue", "gross_profit", "operating_income", "net_income", "cfo", "capex", "inventory", "lease_liabilities"]])
