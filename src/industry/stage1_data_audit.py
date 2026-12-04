"""
Phase 4 — Stage 1: Data Availability Audit & Source Acquisition.

Read-only with respect to Phases 1-3. Caches new raw peer CompanyFacts and
FRED FX series under data/raw/peers/ and data/raw/macro/, and writes Stage 1
audit deliverables under data/processed/nke/industry/.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.ingestion.sec_client import fetch_company_facts, fetch_company_submissions
from erp_core.macro import fetch_fred_series

SEC_COMPANIES = {
    "NKE":  {"cik": "0000320187", "role": "Subject", "expected_basis": "US_GAAP_ASC842"},
    "LULU": {"cik": "0001397187", "role": "Peer (specialist_premium)", "expected_basis": "US_GAAP_ASC842"},
    "DECK": {"cik": "0000910521", "role": "Peer (specialist_premium)", "expected_basis": "US_GAAP_ASC842"},
    "COLM": {"cik": "0001050797", "role": "Peer (adjacent_outdoor)", "expected_basis": "US_GAAP_ASC842"},
    "UAA":  {"cik": "0001336917", "role": "Peer (athletic_sportswear)", "expected_basis": "US_GAAP_ASC842"},
    "VFC":  {"cik": "0000103379", "role": "Peer (adjacent_outdoor)", "expected_basis": "US_GAAP_ASC842"},
    "ONON": {"cik": "0001858985", "role": "Peer (specialist_premium)", "expected_basis": "IFRS_16"},
}

CONCEPT_CANDIDATES = {
    "revenue": [
        "Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
        "SalesRevenueNet", "RevenueFromContractWithCustomerIncludingAssessedTax", "Revenue"
    ],
    "cost_of_revenue": ["CostOfGoodsAndServicesSold", "CostOfRevenue", "CostOfGoodsSold", "CostOfSales"],
    "gross_profit": ["GrossProfit"],
    "operating_income": ["OperatingIncomeLoss", "ProfitLossFromOperatingActivities"],
    "sga": ["SellingGeneralAndAdministrativeExpense", "SellingAndMarketingExpense", "AdministrativeExpense"],
    "da": ["DepreciationDepletionAndAmortization", "DepreciationAndAmortization", "DepreciationAmortizationAndAccretionNet"],
    "net_income": ["NetIncomeLoss", "ProfitLoss", "ProfitLossAttributableToOwnersOfParent"],
    "inventory": ["InventoryNet", "Inventories"],
    "receivables": ["AccountsReceivableNetCurrent", "TradeAndOtherCurrentReceivables"],
    "accounts_payable": ["AccountsPayableCurrent", "TradeAndOtherCurrentPayables"],
    "ppe_net": ["PropertyPlantAndEquipmentNet", "PropertyPlantAndEquipment"],
    "total_assets": ["Assets"],
    "long_term_debt": ["LongTermDebtNoncurrent", "LongTermDebt", "NoncurrentFinancialLiabilities"],
    "current_debt": ["LongTermDebtCurrent", "ShortTermBorrowings", "CurrentFinancialLiabilities"],
    "lease_liabilities": ["OperatingLeaseLiability", "OperatingLeaseLiabilityNoncurrent", "LeaseLiabilities"],
    "cash": ["CashAndCashEquivalentsAtCarryingValue", "CashAndCashEquivalents"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment", "PurchaseOfPropertyPlantAndEquipmentClassifiedAsInvestingActivities"],
    "cfo": ["NetCashProvidedByUsedInOperatingActivities", "CashFlowsFromUsedInOperatingActivities"],
}

FX_SERIES = {
    "DEXUSEU": {"pair": "USD per 1 EUR", "direction": "multiply EUR by DEXUSEU to get USD", "for_peers": "ADS.DE, PUM.DE"},
    "DEXSZUS": {"pair": "CHF per 1 USD", "direction": "divide CHF by DEXSZUS to get USD", "for_peers": "ONON"},
}


def _audit_companyfacts(ticker: str, cf: dict, expected_basis: str) -> list[dict]:
    facts = cf.get("facts", {})
    taxonomies = list(facts.keys())
    rows = []

    for concept, tags in CONCEPT_CANDIDATES.items():
        found_tax = None
        found_tag = None
        best_years = []
        currencies = set()
        for tax in ("us-gaap", "ifrs-full"):
            tax_dict = facts.get(tax, {})
            for t in tags:
                if t in tax_dict:
                    units = tax_dict[t].get("units", {})
                    for u_name, obs_list in units.items():
                        if any(c in u_name for c in ("USD", "CHF", "EUR")):
                            currencies.add(u_name)
                        fy_rows = [
                            o for o in obs_list
                            if str(o.get("form", "")) in ("10-K", "10-K/A", "20-F", "20-F/A")
                            and str(o.get("fp", "")) == "FY"
                        ]
                        yrs = sorted({int(o["fy"]) for o in fy_rows if o.get("fy")})
                        if len(yrs) > len(best_years):
                            best_years = yrs
                            found_tax = tax
                            found_tag = t
        min_y = min(best_years) if best_years else None
        max_y = max(best_years) if best_years else None
        missing_2015_2025 = [y for y in range(2015, 2026) if y not in best_years]
        rows.append({
            "ticker": ticker,
            "expected_basis": expected_basis,
            "taxonomies_present": ",".join(taxonomies),
            "canonical_concept": concept,
            "matched_taxonomy": found_tax or "NONE",
            "matched_tag": found_tag or "MISSING",
            "currencies_in_tag": ",".join(sorted(currencies)) if currencies else "NONE",
            "n_fy_obs": len(best_years),
            "min_fy": min_y,
            "max_fy": max_y,
            "missing_fy_2015_2025": ",".join(map(str, missing_2015_2025)) if missing_2015_2025 else "None",
            "status": "AVAILABLE" if len(best_years) >= 5 else ("PARTIAL" if best_years else "MISSING"),
        })
    return rows


def main() -> None:
    peer_dir = ROOT / "data" / "raw" / "peers"
    peer_dir.mkdir(parents=True, exist_ok=True)
    macro_dir = ROOT / "data" / "raw" / "macro"
    out_dir = ROOT / "data" / "processed" / "nke" / "industry"
    out_dir.mkdir(parents=True, exist_ok=True)

    today = dt.date.today().isoformat()
    source_rows = []
    audit_rows = []

    print("=== Stage 1: Fetching & Auditing SEC CompanyFacts ===")
    for t, info in SEC_COMPANIES.items():
        cik = info["cik"]
        if t == "NKE":
            cf_path = ROOT / "data" / "raw" / "nike_companyfacts.json"
        else:
            cf_path = peer_dir / f"{t}_companyfacts.json"
            if not cf_path.exists():
                cf_data = fetch_company_facts(cik)
                cf_path.write_text(json.dumps(cf_data), encoding="utf-8")
                time.sleep(0.25)
            sub_path = peer_dir / f"{t}_submissions.json"
            if not sub_path.exists():
                sub_data = fetch_company_submissions(cik)
                sub_path.write_text(json.dumps(sub_data), encoding="utf-8")
                time.sleep(0.25)

        cf = json.loads(cf_path.read_text(encoding="utf-8"))
        c_rows = _audit_companyfacts(t, cf, info["expected_basis"])
        audit_rows.extend(c_rows)
        n_avail = sum(1 for r in c_rows if r["status"] == "AVAILABLE")
        print(f"  {t:5s} (CIK {cik}): {n_avail}/{len(CONCEPT_CANDIDATES)} concepts AVAILABLE (>=5 FYs)")

        source_rows.append({
            "source_id": f"SEC_CF_{t}",
            "category": "SEC CompanyFacts",
            "ticker_or_series": t,
            "source_name": f"SEC EDGAR XBRL CompanyFacts ({cf.get('entityName', t)})",
            "source_url": f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json",
            "retrieval_date": today,
            "accounting_basis": info["expected_basis"],
            "status": "CACHED",
            "limitations": "CompanyFacts excludes dimensional segment breakdowns; custom tags or IFRS-full differences require 10-K/20-F check.",
        })

    audit_df = pd.DataFrame(audit_rows)
    audit_df.to_csv(out_dir / "stage1_sec_coverage_audit.csv", index=False)

    # Audit Nike segment-related tags inside nike_companyfacts.json
    nke_cf = json.loads((ROOT / "data" / "raw" / "nike_companyfacts.json").read_text(encoding="utf-8"))
    seg_rows = []
    for tax, concepts in nke_cf.get("facts", {}).items():
        for cname, cdata in concepts.items():
            if any(k in cname.lower() for k in ("segment", "geographic", "product", "channel", "disaggregat")):
                units = cdata.get("units", {})
                n_obs = sum(len(v) for v in units.values())
                seg_rows.append({
                    "taxonomy": tax,
                    "tag": cname,
                    "label": cdata.get("label", ""),
                    "n_obs": n_obs,
                })
    seg_df = pd.DataFrame(seg_rows)
    seg_df.to_csv(out_dir / "stage1_nike_segment_tags_audit.csv", index=False)
    print(f"\nNike CompanyFacts segment-like tags found: {len(seg_df)} (CompanyFacts flattens XBRL dimensions)")

    # Fetch & audit FRED FX series
    print("\n=== Stage 1: Fetching & Auditing FRED FX Series ===")
    fx_rows = []
    for sid, fmeta in FX_SERIES.items():
        s, meta = fetch_fred_series(sid, cache_dir=macro_dir, max_age_days=7)
        n_miss_2014 = 0
        if s is not None:
            s_14 = s[(s.index >= "2014-01-01") & (s.index <= "2026-11-20")]
            bdays = pd.bdate_range("2014-01-01", "2026-11-20")
            n_miss_2014 = int(len(bdays.difference(s_14.index)))
            ann_avg = s_14.resample("YE").mean()
            print(f"  {sid:8s} ({fmeta['pair']}): {meta['start_date']} -> {meta['end_date']}, "
                  f"n_2014_2026={len(s_14)}, missing_bdays(holidays)={n_miss_2014}, "
                  f"latest={s_14.iloc[-1]:.4f}")
        fx_rows.append({
            "series_id": sid,
            "pair": fmeta["pair"],
            "conversion_direction": fmeta["direction"],
            "target_peers": fmeta["for_peers"],
            "source_url": meta["source"],
            "start_date": meta["start_date"],
            "end_date": meta["end_date"],
            "n_obs_total": meta["n_obs"],
            "missing_weekdays_2014_2026": n_miss_2014,
            "status": meta["status"],
        })
        source_rows.append({
            "source_id": f"FRED_{sid}",
            "category": "FX Rate",
            "ticker_or_series": sid,
            "source_name": f"FRED {fmeta['pair']}",
            "source_url": meta["source"],
            "retrieval_date": today,
            "accounting_basis": "Market FX",
            "status": meta["status"].upper(),
            "limitations": "Daily noon buying rate; bank holidays missing (forward-fill for period-end; arithmetic mean for annual average).",
        })
    pd.DataFrame(fx_rows).to_csv(out_dir / "stage1_fx_audit.csv", index=False)

    # Missing-data & gap report (including non-SEC IFRS peers, segments, tariffs, market share)
    missing_rows = [
        {"gap_id": "GAP-01", "area": "Non-SEC Peers (ADS.DE, PUM.DE)", "severity": "HIGH", "reason": "German IFRS filers do not file with SEC EDGAR; no CompanyFacts JSON.", "resolution_plan": "Curate audited FY2019-FY2025 Annual Report metrics into data/external/industry/ifrs_peers.csv translated via DEXUSEU."},
        {"gap_id": "GAP-02", "area": "ONON History Length & Currency", "severity": "MEDIUM", "reason": "On Holding IPO'd Sept 2021 and reports in CHF under IFRS 16.", "resolution_plan": "Use available FY2021-FY2025 20-F history translated via DEXSZUS; flag shorter sample & IFRS 16 basis."},
        {"gap_id": "GAP-03", "area": "NKE Dimensional Segment Revenue & EBIT", "severity": "HIGH", "reason": "SEC CompanyFacts JSON omits XBRL dimensional breakdowns (Product, Geography, Channel).", "resolution_plan": "Extract Nike 10-K Note 17 (Segment Information) directly from SEC 10-K filings for Product/Geo/Channel + Geo EBIT."},
        {"gap_id": "GAP-04", "area": "Global Industry TAM & Market Share", "severity": "MEDIUM", "reason": "Euromonitor, Circana/NPD, and Statista are paid databases.", "resolution_plan": "Compute Tracked-Universe Share + USITC/UN Comtrade trade share; label any third-party TAM strictly THIRD_PARTY_ESTIMATE or omit."},
        {"gap_id": "GAP-05", "area": "Tariff Rates & Customs Exposure", "severity": "MEDIUM", "reason": "10-K Item 1 discloses manufacturing country %, not unit FOB customs value or HTS breakdown.", "resolution_plan": "Record verified USITC HTS rates + effective dates; explicitly separate disclosed sourcing % from hypothetical margin sensitivity."},
    ]
    # Add any MISSING/PARTIAL concepts from SEC CompanyFacts audit
    for r in audit_rows:
        if r["status"] in ("MISSING", "PARTIAL"):
            missing_rows.append({
                "gap_id": f"SEC-{r['ticker']}-{r['canonical_concept']}",
                "area": f"{r['ticker']} ({r['canonical_concept']})",
                "severity": "LOW" if r["status"] == "PARTIAL" else "MEDIUM",
                "reason": f"CompanyFacts status={r['status']} (n={r['n_fy_obs']}, tag={r['matched_tag']})",
                "resolution_plan": "Verify against peer 10-K/20-F or tag alias before Stage 2 normalization.",
            })
    pd.DataFrame(missing_rows).to_csv(out_dir / "stage1_missing_data_report.csv", index=False)
    pd.DataFrame(source_rows).to_csv(out_dir / "stage1_source_register.csv", index=False)
    print(f"\nStage 1 audit artifacts saved to {out_dir}")


if __name__ == "__main__":
    main()
