"""
Phase 4 — Stage 2: Intermediate Normalized Research-Data Layer.

Reads raw SEC CompanyFacts JSONs, cached ADS.DE / PUM.DE IFRS statements,
FRED FX series (DEXUSEU, DEXSZUS), and curated NKE 10-K external tables.
Produces standardized, provenance-tracked normalized CSVs in
data/processed/nke/industry/:
  - normalized_peer_financials.csv
  - normalized_nke_segments.csv
  - normalized_sourcing_concentration.csv
  - normalized_tariff_schedule.csv

CRITICAL RULES:
- Preserves original local-currency reported values alongside USD translations.
- Distinguishes value_status: reported | derived | estimated | unavailable | confirmed_zero.
- Never silently converts missing tags into zero.
- Never sums or reconciles across different segment dimensions.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.adapters import get_statement
from erp_core.macro import fetch_fred_series

PEER_META = {
    "NKE":  {"cik": "0000320187", "group": "subject",             "basis": "US_GAAP_ASC842", "lease": "operating_in_ebit",     "cur": "USD"},
    "ADS.DE": {"cik": None,       "group": "direct_global",       "basis": "IFRS_16",        "lease": "capitalized_on_bs",     "cur": "EUR"},
    "PUM.DE": {"cik": None,       "group": "direct_global",       "basis": "IFRS_16",        "lease": "capitalized_on_bs",     "cur": "EUR"},
    "ONON": {"cik": "0001858985", "group": "specialist_premium",  "basis": "IFRS_16",        "lease": "capitalized_on_bs",     "cur": "CHF"},
    "DECK": {"cik": "0000910521", "group": "specialist_premium",  "basis": "US_GAAP_ASC842", "lease": "operating_in_ebit",     "cur": "USD"},
    "LULU": {"cik": "0001397187", "group": "specialist_premium",  "basis": "US_GAAP_ASC842", "lease": "operating_in_ebit",     "cur": "USD"},
    "UAA":  {"cik": "0001336917", "group": "athletic_sportswear", "basis": "US_GAAP_ASC842", "lease": "operating_in_ebit",     "cur": "USD"},
    "VFC":  {"cik": "0000103379", "group": "adjacent_outdoor",    "basis": "US_GAAP_ASC842", "lease": "operating_in_ebit",     "cur": "USD"},
    "COLM": {"cik": "0001050797", "group": "adjacent_outdoor",    "basis": "US_GAAP_ASC842", "lease": "operating_in_ebit",     "cur": "USD"},
}

FLOW_METRICS = {
    "revenue", "cost_of_revenue", "gross_profit", "operating_income", "sga",
    "da", "net_income", "capex", "cfo", "lease_interest", "lease_payments",
}

STOCK_METRICS = {
    "inventory", "receivables", "accounts_payable", "ppe_net", "total_assets",
    "long_term_debt", "current_debt", "lease_liabilities", "cash", "equity",
}

SEC_TAG_MAP = {
    "revenue": ("duration", ["RevenueFromContractsWithCustomers", "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet"]),
    "cost_of_revenue": ("duration", ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold", "CostOfSales"]),
    "gross_profit": ("duration", ["GrossProfit"]),
    "operating_income": ("duration", ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"]),
    "sga": ("duration", ["SellingGeneralAndAdministrativeExpense"]),
    "da": ("duration", ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "AdjustmentsForDepreciationAndAmortisationExpense"]),
    "net_income": ("duration", ["NetIncomeLoss", "ProfitLoss", "ProfitLossAttributableToOwnersOfParent"]),
    "capex": ("duration", ["PaymentsToAcquirePropertyPlantAndEquipment", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"]),
    "cfo": ("duration", ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"]),
    "lease_interest": ("duration", ["InterestExpenseOnLeaseLiabilities"]),
    "lease_payments": ("duration", ["PaymentsOfLeaseLiabilitiesClassifiedAsFinancingActivities"]),
    "inventory": ("instant", ["InventoryNet", "Inventories"]),
    "receivables": ("instant", ["AccountsReceivableNetCurrent", "ReceivablesNetCurrent", "CurrentTradeReceivables"]),
    "accounts_payable": ("instant", ["AccountsPayableCurrent", "AccountsPayableTradeCurrent", "TradeAndOtherCurrentPayablesToTradeSuppliers"]),
    "ppe_net": ("instant", ["PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipment"]),
    "total_assets": ("instant", ["Assets"]),
    "long_term_debt": ("instant", ["LongTermDebtNoncurrent", "LongTermDebt", "NoncurrentBorrowings"]),
    "current_debt": ("instant", ["LongTermDebtCurrent", "ShortTermBorrowings"]),
    "lease_liabilities": ("instant", ["OperatingLeaseLiability", "LeaseLiabilities"]),
    "cash": ("instant", ["CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"]),
    "equity": ("instant", ["StockholdersEquity", "EquityAttributableToOwnersOfParent"]),
}


def _fx_rates_for_period(
    currency: str,
    period_start: str | None,
    period_end: str,
    dexuseu: pd.Series,
    dexszus: pd.Series,
) -> tuple[float, float]:
    """Return (avg_to_usd, end_to_usd) multiplier to convert local currency -> USD."""
    if currency == "USD":
        return 1.0, 1.0
    end_dt = pd.Timestamp(period_end)
    start_dt = pd.Timestamp(period_start) if period_start else (end_dt - pd.DateOffset(years=1) + pd.Timedelta(days=1))

    if currency == "EUR":
        # DEXUSEU = USD per 1 EUR -> multiply EUR by DEXUSEU
        s_end = dexuseu.loc[:end_dt].dropna()
        s_avg = dexuseu.loc[start_dt:end_dt].dropna()
        return float(s_avg.mean()), float(s_end.iloc[-1])
    if currency == "CHF":
        # DEXSZUS = CHF per 1 USD -> divide CHF by DEXSZUS (multiplier = 1 / DEXSZUS)
        s_end = dexszus.loc[:end_dt].dropna()
        s_avg = dexszus.loc[start_dt:end_dt].dropna()
        return float((1.0 / s_avg).mean()), float(1.0 / s_end.iloc[-1])
    raise ValueError(f"Unsupported currency: {currency}")


def _extract_sec_peer_rows(
    ticker: str,
    meta: dict,
    dexuseu: pd.Series,
    dexszus: pd.Series,
    min_fy: int = 2019,
) -> list[dict]:
    if ticker == "NKE":
        cf_path = ROOT / "data" / "raw" / "nike_companyfacts.json"
    else:
        cf_path = ROOT / "data" / "raw" / "peers" / f"{ticker}_companyfacts.json"
    cf = json.loads(cf_path.read_text(encoding="utf-8"))
    facts = cf.get("facts", {})
    tax_name = "ifrs-full" if meta["basis"].startswith("IFRS") else "us-gaap"
    tax_dict = facts.get(tax_name, {})
    cur = meta["cur"]
    cik = meta["cik"]
    url_base = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"

    # Determine annual FY periods from revenue tag
    rev_obs = []
    for t in SEC_TAG_MAP["revenue"][1]:
        if t in tax_dict and cur in tax_dict[t].get("units", {}):
            for o in tax_dict[t]["units"][cur]:
                if str(o.get("form", "")) in ("10-K", "10-K/A", "20-F", "20-F/A") and str(o.get("fp", "")) == "FY":
                    if o.get("start") and o.get("end"):
                        days = (pd.Timestamp(o["end"]) - pd.Timestamp(o["start"])).days
                        if 330 <= days <= 380:
                            rev_obs.append(o)
            if rev_obs:
                break

    # Map fiscal_year -> latest filed full-year period_start, period_end
    fy_windows: dict[int, tuple[str, str]] = {}
    for o in sorted(rev_obs, key=lambda x: (x.get("filed", ""), x.get("fy", 0))):
        pe = str(o["end"])[:10]
        ps = str(o["start"])[:10]
        fy = int(pd.Timestamp(pe).year)
        # For Nike (May 31 FYE), 2026-05-31 -> FY 2026; for Jan/Feb retailers (LULU), Jan 2026 -> FY 2025/2026 label by end year
        if fy >= min_fy:
            fy_windows[fy] = (ps, pe)

    rows = []
    for fy in sorted(fy_windows.keys()):
        ps, pe = fy_windows[fy]
        fx_avg, fx_end = _fx_rates_for_period(cur, ps, pe, dexuseu, dexszus)
        comp_flag = "Comparable (US GAAP)" if meta["basis"] == "US_GAAP_ASC842" else "IFRS_16_Lease_Capitalized (Compare EBIT/GM; EBITDA/Debt non-comparable w/o adj)"

        extracted: dict[str, dict] = {}
        for metric, (kind, tags) in SEC_TAG_MAP.items():
            matched_val = None
            matched_tag = None
            matched_acc = None
            n_vintages = 0
            for tag in tags:
                if tag not in tax_dict or cur not in tax_dict[tag].get("units", {}):
                    continue
                cands = []
                for o in tax_dict[tag]["units"][cur]:
                    if str(o.get("end", ""))[:10] != pe:
                        continue
                    if kind == "duration":
                        if str(o.get("start", ""))[:10] != ps:
                            continue
                    elif o.get("start"):
                        continue
                    if str(o.get("form", "")) in ("10-K", "10-K/A", "20-F", "20-F/A"):
                        cands.append(o)
                if cands:
                    cands.sort(key=lambda x: x.get("filed", ""))
                    vals_set = {float(x["val"]) for x in cands}
                    n_vintages = len(vals_set)
                    matched_val = float(cands[-1]["val"]) / 1e6
                    if metric in ("capex", "lease_payments"):
                        matched_val = abs(matched_val)
                    matched_tag = f"{tax_name}:{tag}"
                    matched_acc = str(cands[-1].get("accn", ""))
                    break

            if matched_val is not None:
                fx_mult = fx_avg if metric in FLOW_METRICS else fx_end
                extracted[metric] = {
                    "val_local": matched_val,
                    "val_usd": matched_val * fx_mult,
                    "status": "reported",
                    "deriv": "Direct XBRL tag",
                    "tag": matched_tag,
                    "acc": matched_acc,
                    "restated": n_vintages > 1,
                }
            else:
                extracted[metric] = {
                    "val_local": np.nan,
                    "val_usd": np.nan,
                    "status": "unavailable",
                    "deriv": "Tag absent in CompanyFacts",
                    "tag": "NONE",
                    "acc": "",
                    "restated": False,
                }

        # Derive gross_profit or operating_income ONLY if constituent reported metrics exist
        if extracted["gross_profit"]["status"] == "unavailable":
            r_v = extracted["revenue"]["val_local"]
            c_v = extracted["cost_of_revenue"]["val_local"]
            if np.isfinite(r_v) and np.isfinite(c_v):
                gp_loc = r_v - c_v
                extracted["gross_profit"] = {
                    "val_local": gp_loc, "val_usd": gp_loc * fx_avg,
                    "status": "derived", "deriv": "revenue - cost_of_revenue",
                    "tag": "DERIVED", "acc": extracted["revenue"]["acc"], "restated": False,
                }
        if extracted["operating_income"]["status"] == "unavailable":
            gp_v = extracted["gross_profit"]["val_local"]
            sga_v = extracted["sga"]["val_local"]
            if np.isfinite(gp_v) and np.isfinite(sga_v):
                ebit_loc = gp_v - sga_v
                extracted["operating_income"] = {
                    "val_local": ebit_loc, "val_usd": ebit_loc * fx_avg,
                    "status": "derived", "deriv": "gross_profit - sga",
                    "tag": "DERIVED", "acc": extracted["gross_profit"]["acc"], "restated": False,
                }

        # For NKE inventory: CompanyFacts InventoryNet ends in 2011; use canonical get_statement('NKE')
        if ticker == "NKE" and extracted["inventory"]["status"] == "unavailable":
            canon_nke = get_statement("NKE", "annual", basis="latest", root=ROOT)
            if fy in canon_nke.index and pd.notna(canon_nke.loc[fy, "inventory"]):
                inv_val = float(canon_nke.loc[fy, "inventory"])
                extracted["inventory"] = {
                    "val_local": inv_val, "val_usd": inv_val * fx_end,
                    "status": "derived",
                    "deriv": "Canonical SEC normalized statement (get_statement('NKE'))",
                    "tag": "nike_normalized_financial_facts:inventory",
                    "acc": extracted["revenue"]["acc"],
                    "restated": False,
                }

        for metric, info_m in extracted.items():
            rows.append({
                "ticker": ticker,
                "peer_group": meta["group"],
                "fiscal_year": fy,
                "period_start": ps,
                "period_end": pe,
                "accounting_basis": meta["basis"],
                "lease_treatment": meta["lease"],
                "comparability_flag": comp_flag,
                "local_currency": cur,
                "unit": "millions",
                "fx_rate_avg_to_usd": round(fx_avg, 6),
                "fx_rate_end_to_usd": round(fx_end, 6),
                "metric_name": metric,
                "value_local_m": round(info_m["val_local"], 3) if np.isfinite(info_m["val_local"]) else np.nan,
                "value_usd_m": round(info_m["val_usd"], 3) if np.isfinite(info_m["val_usd"]) else np.nan,
                "value_status": info_m["status"],
                "derivation_method": info_m["deriv"],
                "source_tag": info_m["tag"],
                "source_accession": info_m["acc"],
                "source_url": url_base,
                "restatement_flag": info_m["restated"],
            })
    return rows


def _extract_ifrs_yfinance_rows(
    ticker: str,
    meta: dict,
    dexuseu: pd.Series,
    dexszus: pd.Series,
    min_fy: int = 2019,
) -> list[dict]:
    ext = ROOT / "data" / "external" / "industry"
    stem = ticker.replace(".", "_")
    inc = pd.read_csv(ext / f"{stem}_income_stmt_raw.csv", index_col=0)
    bs = pd.read_csv(ext / f"{stem}_balance_sheet_raw.csv", index_col=0)
    cf = pd.read_csv(ext / f"{stem}_cashflow_raw.csv", index_col=0)

    yf_map = {
        "revenue": (inc, ["Total Revenue"]),
        "cost_of_revenue": (inc, ["Cost Of Revenue"]),
        "gross_profit": (inc, ["Gross Profit"]),
        "operating_income": (inc, ["Operating Income", "EBIT"]),
        "sga": (inc, ["Selling General And Administration"]),
        "da": (cf, ["Depreciation And Amortization"]),
        "net_income": (inc, ["Net Income"]),
        "capex": (cf, ["Capital Expenditure"]),
        "cfo": (cf, ["Operating Cash Flow"]),
        "inventory": (bs, ["Inventory"]),
        "receivables": (bs, ["Accounts Receivable"]),
        "accounts_payable": (bs, ["Accounts Payable"]),
        "ppe_net": (bs, ["Net PPE"]),
        "total_assets": (bs, ["Total Assets"]),
        "long_term_debt": (bs, ["Long Term Debt"]),
        "current_debt": (bs, ["Current Debt"]),
        "lease_liabilities": (bs, ["Long Term Capital Lease Obligation", "Capital Lease Obligations"]),
        "cash": (bs, ["Cash And Cash Equivalents"]),
        "equity": (bs, ["Stockholders Equity", "Common Stock Equity"]),
    }

    off_path = ext / "ifrs_official_verification.csv"
    off_df = pd.read_csv(off_path) if off_path.exists() else pd.DataFrame()
    off_map = {}
    for _, r in off_df.iterrows():
        off_map[(r["ticker"], int(r["fiscal_year"]), r["metric_name"])] = r

    dates = sorted({c for c in inc.columns if int(str(c)[:4]) >= min_fy})
    rows = []
    cur = meta["cur"]
    for d_str in dates:
        pe = str(d_str)[:10]
        fy = int(pe[:4])
        ps = f"{fy}-01-01"
        fx_avg, fx_end = _fx_rates_for_period(cur, ps, pe, dexuseu, dexszus)
        for metric, (df_src, row_names) in yf_map.items():
            off_hit = off_map.get((ticker, fy, metric))
            if off_hit is not None:
                val_loc = float(off_hit["value_local_m"])
                status = "reported"
                deriv = f"Official Annual Report ({off_hit['source_report']} — {off_hit['note_or_section']})"
                comp_flag = "IFRS_16_Official_Report_Verified"
                matched_row = str(off_hit["note_or_section"])
                src_acc = str(off_hit["source_report"])
                src_url = str(off_hit["source_url"])
            else:
                val_loc = np.nan
                matched_row = "NONE"
                if d_str in df_src.columns:
                    for rn in row_names:
                        if rn in df_src.index and pd.notna(df_src.loc[rn, d_str]):
                            val_loc = float(df_src.loc[rn, d_str]) / 1e6
                            if metric == "capex":
                                val_loc = abs(val_loc)
                            matched_row = rn
                            break
                status = "reported" if np.isfinite(val_loc) else "unavailable"
                deriv = "Secondary yfinance extract (not independently verified)" if status == "reported" else "Absent in cached statement"
                comp_flag = "IFRS_16_Secondary_yfinance_Unverified (not independently verified)"
                src_acc = f"YFINANCE_EXTRACT_{fy}"
                src_url = f"https://finance.yahoo.com/quote/{ticker}/financials"
            fx_mult = fx_avg if metric in FLOW_METRICS else fx_end
            rows.append({
                "ticker": ticker,
                "peer_group": meta["group"],
                "fiscal_year": fy,
                "period_start": ps,
                "period_end": pe,
                "accounting_basis": meta["basis"],
                "lease_treatment": meta["lease"],
                "comparability_flag": comp_flag,
                "local_currency": cur,
                "unit": "millions",
                "fx_rate_avg_to_usd": round(fx_avg, 6),
                "fx_rate_end_to_usd": round(fx_end, 6),
                "metric_name": metric,
                "value_local_m": round(val_loc, 3) if np.isfinite(val_loc) else np.nan,
                "value_usd_m": round(val_loc * fx_mult, 3) if np.isfinite(val_loc) else np.nan,
                "value_status": status,
                "derivation_method": deriv,
                "source_tag": matched_row,
                "source_accession": src_acc,
                "source_url": src_url,
                "restatement_flag": False,
            })
    return rows


def build_normalized_segments(out_dir: Path) -> pd.DataFrame:
    """
    Build normalized_nke_segments.csv with independent Product, Geography, and Channel
    reconciliations against canonical consolidated revenue. Never sums across dimensions.
    Preserves unreconciled differences neutrally without inventing attributions.
    """
    seg = pd.read_csv(ROOT / "data/external/industry/nke_10k_segments_reported.csv")
    canon = get_statement("NKE", "annual", basis="latest", root=ROOT)
    cons_rev = canon["revenue"].to_dict()

    dim_sums = seg.groupby(["dimension", "fiscal_year"])["revenue_usd_m"].sum(min_count=1).to_dict()
    has_unavail = seg.groupby(["dimension", "fiscal_year"])["data_status"].apply(lambda s: (s == "unavailable").any()).to_dict()

    seg["consolidated_revenue_usd_m"] = seg["fiscal_year"].map(cons_rev)
    seg["dimension_sum_usd_m"] = [
        dim_sums[(r["dimension"], r["fiscal_year"])] for _, r in seg.iterrows()
    ]
    seg["dimension_has_unavailable"] = [
        bool(has_unavail[(r["dimension"], r["fiscal_year"])]) for _, r in seg.iterrows()
    ]
    seg["reconciliation_diff_usd_m"] = np.where(
        ~seg["dimension_has_unavailable"],
        seg["consolidated_revenue_usd_m"] - seg["dimension_sum_usd_m"],
        np.nan,
    )
    seg["reconciliation_status"] = np.where(
        seg["dimension_has_unavailable"],
        "incomplete_dimension_disclosures",
        np.where(seg["reconciliation_diff_usd_m"].abs() < 1.0, "reconciled", "unreconciled_difference"),
    )
    seg.to_csv(out_dir / "normalized_nke_segments.csv", index=False)
    return seg


def main() -> None:
    out_dir = ROOT / "data/processed/nke/industry"
    out_dir.mkdir(parents=True, exist_ok=True)
    macro_dir = ROOT / "data/raw/macro"

    dexuseu, _ = fetch_fred_series("DEXUSEU", cache_dir=macro_dir, max_age_days=30)
    dexszus, _ = fetch_fred_series("DEXSZUS", cache_dir=macro_dir, max_age_days=30)

    all_rows = []
    for t, meta in PEER_META.items():
        if meta["cik"] is not None:
            all_rows.extend(_extract_sec_peer_rows(t, meta, dexuseu, dexszus, min_fy=2019))
        else:
            all_rows.extend(_extract_ifrs_yfinance_rows(t, meta, dexuseu, dexszus, min_fy=2019))

    norm_df = pd.DataFrame(all_rows)
    norm_df.to_csv(out_dir / "normalized_peer_financials.csv", index=False)

    seg_df = build_normalized_segments(out_dir)

    # Copy/standardize sourcing & tariff tables into normalized layer
    src_df = pd.read_csv(ROOT / "data/external/industry/nke_10k_sourcing_disclosures.csv")
    src_df.to_csv(out_dir / "normalized_sourcing_concentration.csv", index=False)
    tar_df = pd.read_csv(ROOT / "data/external/industry/verified_tariff_schedule.csv")
    tar_df.to_csv(out_dir / "normalized_tariff_schedule.csv", index=False)

    print("=== Stage 2 Normalized Data Layer Built ===")
    print(f"normalized_peer_financials.csv: {len(norm_df)} rows across {norm_df['ticker'].nunique()} companies")
    print("Value status breakdown:")
    print(norm_df["value_status"].value_counts().to_string())
    print("\nSegment reconciliation summary (dimension x fiscal_year):")
    print(seg_df[["dimension", "fiscal_year", "dimension_sum_usd_m", "consolidated_revenue_usd_m", "reconciliation_diff_usd_m"]].drop_duplicates().to_string(index=False))


if __name__ == "__main__":
    main()
