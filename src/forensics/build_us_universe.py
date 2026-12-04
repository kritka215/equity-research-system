"""
SEC EDGAR + Historical Market-Cap Ingestion for the Phase 7 US Non-Financial Universe.

Reuses src/ingestion/sec_client.py and erp_core/market_data.py.
Implements point-in-time earliest-10-K vintage selection (preserving
restated flags separately), full XBRL provenance, and historical FYE
market capitalization for Altman Z-Score.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import market_data as md
from src.ingestion.sec_client import fetch_company_facts
import yfinance as yf

# (field_name, [ordered_us_gaap_tags], unit, is_flow)
XBRL_SPECS: list[tuple[str, list[str], str, bool]] = [
    ("revenue", [
        "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues",
        "SalesRevenueNet", "SalesRevenueGoodsNet", "RevenueFromContractWithCustomerIncludingAssessedTax",
    ], "USD", True),
    ("cost_of_revenue", [
        "CostOfRevenue", "CostOfGoodsSold", "CostOfGoodsAndServicesSold", "CostOfServices",
    ], "USD", True),
    ("gross_profit", ["GrossProfit"], "USD", True),
    ("sga", ["SellingGeneralAndAdministrativeExpense", "GeneralAndAdministrativeExpense"], "USD", True),
    ("rd_expense", ["ResearchAndDevelopmentExpense", "ResearchAndDevelopmentExpenseExcludingAcquiredInProcessCost"], "USD", True),
    ("other_nonop_income", ["OtherNonoperatingIncomeExpense"], "USD", True),
    ("sm_expense", ["SellingAndMarketingExpense"], "USD", True),
    ("operating_income", ["OperatingIncomeLoss"], "USD", True),
    ("pretax_income", [
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments",
    ], "USD", True),
    ("tax_expense", ["IncomeTaxExpenseBenefit"], "USD", True),
    ("net_income_continuing", ["IncomeLossFromContinuingOperations", "ProfitLoss"], "USD", True),
    ("net_income", ["NetIncomeLoss"], "USD", True),
    ("interest_expense", ["InterestExpense", "InterestExpenseNonoperating", "InterestAndDebtExpense"], "USD", True),
    ("da", [
        "DepreciationDepletionAndAmortization", "DepreciationAndAmortization",
        "DepreciationAmortizationAndAccretionNet", "Depreciation", "DepreciationNonproduction",
    ], "USD", True),
    ("cfo", ["NetCashProvidedByUsedInOperatingActivities"], "USD", True),
    ("capex", ["PaymentsToAcquirePropertyPlantAndEquipment"], "USD", True),
    ("sbc", ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"], "USD", True),
    ("cash", ["CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments"], "USD", False),
    ("receivables", ["AccountsReceivableNetCurrent", "AccountsNotesAndLoansReceivableNetCurrent", "ReceivablesNetCurrent"], "USD", False),
    ("inventory", ["InventoryNet", "InventoryFinishedGoodsNetOfReserves"], "USD", False),
    ("current_assets", ["AssetsCurrent"], "USD", False),
    ("ppe_net", ["PropertyPlantAndEquipmentNet"], "USD", False),
    ("goodwill", ["Goodwill"], "USD", False),
    ("intangibles", ["FiniteLivedIntangibleAssetsNet", "IntangibleAssetsNetExcludingGoodwill"], "USD", False),
    ("total_assets", ["Assets"], "USD", False),
    ("accounts_payable", ["AccountsPayableCurrent"], "USD", False),
    ("current_liabilities", ["LiabilitiesCurrent"], "USD", False),
    ("short_term_debt", ["LongTermDebtCurrent", "ShortTermBorrowings", "DebtCurrent"], "USD", False),
    ("long_term_debt", ["LongTermDebtNoncurrent", "LongTermDebt"], "USD", False),
    ("total_liabilities", ["Liabilities"], "USD", False),
    ("retained_earnings", ["RetainedEarningsAccumulatedDeficit"], "USD", False),
    ("equity", ["StockholdersEquity"], "USD", False),
    ("shares_basic", ["WeightedAverageNumberOfSharesOutstandingBasic"], "shares", True),
    ("shares_diluted", ["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares", True),
    ("shares_ending", ["CommonStockSharesOutstanding"], "shares", False),
]


def derive_operating_income_safely(
    w: dict,
    *,
    company_has_rd: bool = False,
    company_has_other_nonop: bool = False,
) -> tuple[float, str]:
    """
    Validate or conservatively derive EBIT only when economically equivalent.

    - Reported OperatingIncomeLoss -> valid_reported
    - GP - SGA -> valid_derived_gp_sga ONLY when R&D is not separately reported
      anywhere in the company's 10-K history and sector is not Energy & Materials
    - Pretax + Interest -> valid_derived_pretax_int ONLY when OtherNonoperatingIncomeExpense
      is not present (no material non-operating contamination)
    """
    oi = w.get("operating_income")
    if pd.notna(oi):
        return float(oi), "valid_reported"

    gp, sga = w.get("gross_profit"), w.get("sga")
    rd = w.get("rd_expense")
    sector = str(w.get("sector", ""))
    if pd.notna(gp) and pd.notna(sga):
        if pd.notna(rd) or company_has_rd or sector == "Energy & Materials":
            return np.nan, "requires_review_excluded_rd_or_upstream_opex"
        return float(gp) - float(sga), "valid_derived_gp_sga"

    pt, ie = w.get("pretax_income"), w.get("interest_expense")
    other_nonop = w.get("other_nonop_income")
    if pd.notna(pt) and pd.notna(ie):
        if pd.notna(other_nonop) or company_has_other_nonop:
            return np.nan, "requires_review_nonoperating_contamination"
        return float(pt) + float(ie), "valid_derived_pretax_int"

    return np.nan, "missing_input"


def _load_or_fetch_cf(ticker: str, cik: str) -> dict:
    sec_dir = ROOT / "data/raw/sec/forensics"
    sec_dir.mkdir(parents=True, exist_ok=True)
    p = sec_dir / f"{ticker}_companyfacts.json"
    if not p.exists():
        # Reuse existing msft_companyfacts.json if ticker == MSFT
        alt = ROOT / f"data/raw/sec/{ticker.lower()}_companyfacts.json"
        if alt.exists():
            return json.loads(alt.read_text(encoding="utf-8"))
        data = fetch_company_facts(cik)
        p.write_text(json.dumps(data), encoding="utf-8")
        time.sleep(0.15)
        return data
    return json.loads(p.read_text(encoding="utf-8"))


def _extract_pit_annual_obs(us_gaap: dict, tags: list[str], unit: str, is_flow: bool,
                            min_fy: int, max_fy: int) -> dict[int, dict]:
    """
    Extract annual 10-K observations using earliest filing vintage (point-in-time)
    while recording any subsequent restatement.
    """
    by_fy: dict[int, list[dict]] = {}
    for tag in tags:
        if tag not in us_gaap:
            continue
        entries = us_gaap[tag].get("units", {}).get(unit, [])
        for x in entries:
            if x.get("form") != "10-K":
                continue
            end_s = str(x.get("end", ""))
            if len(end_s) < 10:
                continue
            if is_flow:
                start_s = str(x.get("start", ""))
                if len(start_s) < 10:
                    continue
                try:
                    dur = (dt.date.fromisoformat(end_s) - dt.date.fromisoformat(start_s)).days
                except ValueError:
                    continue
                if not (340 <= dur <= 380):
                    continue
            # Assign fiscal year from period end (if Jan 1-5 52-week year, belong to prior year)
            end_dt = dt.date.fromisoformat(end_s)
            fy = end_dt.year - 1 if (end_dt.month == 1 and end_dt.day <= 10) else end_dt.year
            if not (min_fy <= fy <= max_fy):
                continue
            by_fy.setdefault(fy, []).append({
                "val": float(x["val"]) / 1e6,
                "filed": str(x.get("filed", "")),
                "accn": str(x.get("accn", "")),
                "tag": f"us-gaap:{tag}",
                "period_start": str(x.get("start", end_s)),
                "period_end": end_s,
            })
        if len(by_fy) >= 4:
            break

    out: dict[int, dict] = {}
    for fy, cands in by_fy.items():
        cands_sorted = sorted(cands, key=lambda r: r["filed"])
        pit = cands_sorted[0]       # earliest 10-K filing vintage
        latest = cands_sorted[-1]   # latest filing vintage
        restated = abs(latest["val"] - pit["val"]) > 1.0
        out[fy] = {
            **pit,
            "latest_val": latest["val"],
            "restated_flag": restated,
        }
    return out


def ingest_company(comp: dict, min_fy: int = 2019, max_fy: int = 2026) -> tuple[pd.DataFrame, pd.DataFrame]:
    ticker = comp["ticker"]
    cik = comp["cik"]
    cf = _load_or_fetch_cf(ticker, cik)
    us_gaap = cf.get("facts", {}).get("us-gaap", {})

    extracted = {
        name: _extract_pit_annual_obs(us_gaap, tags, unit, is_flow, min_fy, max_fy)
        for name, tags, unit, is_flow in XBRL_SPECS
    }

    # Determine available fiscal years (require revenue & total_assets)
    fys = sorted(set(extracted["revenue"].keys()) & set(extracted["total_assets"].keys()))
    if not fys:
        return pd.DataFrame(), pd.DataFrame()

    # Fetch historical prices (split-adjusted Close, NOT dividend-adjusted Adj Close) & stock splits
    px_df = md.get_prices(ticker, start=f"{min_fy - 1}-01-01", end="2026-11-25",
                          cache_dir=ROOT / "data/raw/prices", max_age_days=30)
    close_s = px_df["Close"].dropna() if ("Close" in px_df.columns and not px_df.empty) else pd.Series(dtype=float)

    splits_dir = ROOT / "data/raw/splits"
    splits_dir.mkdir(parents=True, exist_ok=True)
    splits_p = splits_dir / f"{ticker}_splits.csv"
    if not splits_p.exists():
        sp_raw = yf.Ticker(ticker).splits
        if sp_raw is not None and not sp_raw.empty:
            sp_df = pd.DataFrame({"split_date": [str(d)[:10] for d in sp_raw.index], "ratio": sp_raw.values})
        else:
            sp_df = pd.DataFrame(columns=["split_date", "ratio"])
        sp_df.to_csv(splits_p, index=False)
    else:
        sp_df = pd.read_csv(splits_p)

    comp_has_rd = bool(extracted["rd_expense"])
    comp_has_nonop = bool(extracted["other_nonop_income"])
    prov_rows = []
    panel_rows = []
    for fy in fys:
        pend = extracted["total_assets"][fy]["period_end"]
        w: dict[str, object] = {
            "ticker": ticker,
            "company_name": comp["name"],
            "cik": cik,
            "sector": comp["sector"],
            "altman_type": comp["altman_type"],
            "fiscal_year": fy,
            "period_end": pend,
            "filing_date": extracted["total_assets"][fy]["filed"],
        }
        for name, _, unit, _ in XBRL_SPECS:
            obs = extracted[name].get(fy)
            if obs is not None:
                val = obs["val"]
                w[name] = val
                prov_rows.append({
                    "ticker": ticker, "company_name": comp["name"], "cik": cik,
                    "fiscal_year": fy, "fiscal_period": "FY", "period_end": obs["period_end"],
                    "filing_date": obs["filed"], "accession_number": obs["accn"],
                    "xbrl_tag": obs["tag"], "unit": "USD_M" if unit == "USD" else "shares_M",
                    "original_reported_value": round(val, 4),
                    "latest_restated_value": round(obs["latest_val"], 4),
                    "restated_flag": obs["restated_flag"],
                    "source": "SEC_EDGAR_CompanyFacts_PIT",
                    "transformation": "divided_by_1e6_earliest_10K_vintage",
                    "data_quality_status": "valid",
                })
            else:
                w[name] = np.nan

        # Derive gross_profit if absent and revenue & cost_of_revenue exist
        if pd.isna(w.get("gross_profit")) and pd.notna(w.get("revenue")) and pd.notna(w.get("cost_of_revenue")):
            w["gross_profit"] = float(w["revenue"]) - float(w["cost_of_revenue"])
        # Derive sga if absent and gross_profit & operating_income exist
        if pd.isna(w.get("sga")) and pd.notna(w.get("gross_profit")) and pd.notna(w.get("operating_income")):
            w["sga"] = float(w["gross_profit"]) - float(w["operating_income"])
        # Conservative EBIT derivation (only where accounting bridge is complete)
        oi_val, oi_status = derive_operating_income_safely(
            w, company_has_rd=comp_has_rd, company_has_other_nonop=comp_has_nonop
        )
        w["operating_income"] = oi_val
        w["operating_income_status"] = oi_status
        # Derive net_income_continuing fallback = net_income if NI_cont tag missing
        if pd.isna(w.get("net_income_continuing")) and pd.notna(w.get("net_income")):
            w["net_income_continuing"] = w["net_income"]
        # Derive total_liabilities if absent and total_assets & equity exist
        if pd.isna(w.get("total_liabilities")) and pd.notna(w.get("total_assets")) and pd.notna(w.get("equity")):
            w["total_liabilities"] = float(w["total_assets"]) - float(w["equity"])
        # CapEx positive outflow convention
        if pd.notna(w.get("capex")):
            w["capex"] = abs(float(w["capex"]))

        # Point-in-time FYE market cap: unadjust split-adjusted Close to match pre-split earliest-10K shares
        fye_px_adj = np.nan
        fye_px_unadj = np.nan
        cum_split = 1.0
        mkt_cap = np.nan
        if not close_s.empty:
            sub_px = close_s.loc[:pend]
            if not sub_px.empty:
                fye_px_adj = float(sub_px.iloc[-1])
                if not sp_df.empty:
                    future_splits = sp_df[sp_df["split_date"] > pend]["ratio"].astype(float)
                    if not future_splits.empty:
                        cum_split = float(np.prod(future_splits.values))
                fye_px_unadj = fye_px_adj * cum_split
                sh = w.get("shares_ending") if pd.notna(w.get("shares_ending")) else w.get("shares_diluted")
                if pd.notna(sh):
                    mkt_cap = fye_px_unadj * float(sh)
        w["fye_share_price_split_adj"] = round(fye_px_adj, 2) if pd.notna(fye_px_adj) else np.nan
        w["cum_split_factor"] = round(cum_split, 4)
        w["fye_share_price"] = round(fye_px_unadj, 2) if pd.notna(fye_px_unadj) else np.nan
        w["market_cap"] = round(mkt_cap, 2) if pd.notna(mkt_cap) else np.nan
        panel_rows.append(w)

    return pd.DataFrame(panel_rows), pd.DataFrame(prov_rows)


def build_universe(cfg_path: Path | None = None, tickers: list[str] | None = None) -> tuple[pd.DataFrame, pd.DataFrame]:
    cfg_p = cfg_path or (ROOT / "config/forensic_universe.yaml")
    cfg = yaml.safe_load(cfg_p.read_text(encoding="utf-8"))
    min_fy, max_fy = int(cfg["min_fiscal_year"]), int(cfg["max_fiscal_year"])
    comps = cfg["companies"]
    if tickers:
        tset = {t.upper() for t in tickers}
        comps = [c for c in comps if c["ticker"].upper() in tset]

    all_panel, all_prov = [], []
    for comp in comps:
        try:
            p_df, pr_df = ingest_company(comp, min_fy=min_fy, max_fy=max_fy)
            if not p_df.empty:
                all_panel.append(p_df)
                all_prov.append(pr_df)
        except Exception as exc:
            print(f"  [WARN] {comp['ticker']} skipped: {exc}")

    panel_df = pd.concat(all_panel, ignore_index=True) if all_panel else pd.DataFrame()
    prov_df = pd.concat(all_prov, ignore_index=True) if all_prov else pd.DataFrame()
    return panel_df, prov_df


if __name__ == "__main__":
    p, pr = build_universe()
    print(f"Universe ingested: {p['ticker'].nunique()} companies, {len(p)} company-years, {len(pr)} provenance rows")
