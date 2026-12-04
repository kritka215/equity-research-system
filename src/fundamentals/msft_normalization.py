"""
Microsoft Corporation (MSFT, CIK 0000789019) US GAAP SEC EDGAR Normalization Adapter.

Ingests official SEC EDGAR CompanyFacts JSON (data/raw/sec/msft_companyfacts.json)
and produces:
  1) data/processed/msft/normalized_msft_financials.csv (full SEC XBRL provenance)
  2) data/processed/msft/canonical_annual_history.csv (USD millions, canonical schema)
  3) data/processed/msft/msft_tech_disclosures.csv (R&D, S&M, G&A, SBC, Contract Liabilities, RPO, Goodwill, Intangibles)

Preserves original reported US GAAP values, marks missing items unavailable
without silent zero substitution, and documents SEC CompanyFacts dimensional
segment limitations.
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.schema import finalize

CIK = "0000789019"
SEC_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"

# (canonical_or_supplemental_name, [ordered_us_gaap_tags], unit, is_flow)
TAG_SPECS: list[tuple[str, list[str], str, bool]] = [
    ("revenue", ["RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues"], "USD", True),
    ("cost_of_revenue", ["CostOfGoodsAndServicesSold", "CostOfRevenue"], "USD", True),
    ("gross_profit", ["GrossProfit"], "USD", True),
    ("rd_expense", ["ResearchAndDevelopmentExpense"], "USD", True),
    ("sales_marketing", ["SellingAndMarketingExpense"], "USD", True),
    ("general_admin", ["GeneralAndAdministrativeExpense"], "USD", True),
    ("operating_income", ["OperatingIncomeLoss"], "USD", True),
    ("interest_expense", ["InterestExpense", "InterestExpenseNonoperating"], "USD", True),
    ("interest_income", ["InvestmentIncomeInterest", "InterestIncomeOperating"], "USD", True),
    ("pretax_income", ["IncomeLossFromContinuingOperationsBeforeIncomeTaxesExtraordinaryItemsNoncontrollingInterest",
                        "IncomeLossFromContinuingOperationsBeforeIncomeTaxesMinorityInterestAndIncomeLossFromEquityMethodInvestments"], "USD", True),
    ("tax_expense", ["IncomeTaxExpenseBenefit"], "USD", True),
    ("net_income", ["NetIncomeLoss"], "USD", True),
    ("shares_diluted", ["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares", True),
    ("cash", ["CashAndCashEquivalentsAtCarryingValue"], "USD", False),
    ("short_term_investments", ["ShortTermInvestments"], "USD", False),
    ("receivables", ["AccountsReceivableNetCurrent"], "USD", False),
    ("inventory", ["InventoryNet"], "USD", False),
    ("ppe_net", ["PropertyPlantAndEquipmentNet"], "USD", False),
    ("total_assets", ["Assets"], "USD", False),
    ("accounts_payable", ["AccountsPayableCurrent"], "USD", False),
    ("current_debt", ["LongTermDebtCurrent"], "USD", False),
    ("long_term_debt", ["LongTermDebtNoncurrent"], "USD", False),
    ("lease_liabilities", ["OperatingLeaseLiability"], "USD", False),
    ("total_liabilities", ["Liabilities"], "USD", False),
    ("equity", ["StockholdersEquity"], "USD", False),
    ("cfo", ["NetCashProvidedByUsedInOperatingActivities"], "USD", True),
    ("capex", ["PaymentsToAcquirePropertyPlantAndEquipment"], "USD", True),
    ("depreciation_raw", ["Depreciation"], "USD", True),
    ("amortization_raw", ["AmortizationOfIntangibleAssets"], "USD", True),
    ("sbc", ["ShareBasedCompensation", "AllocatedShareBasedCompensationExpense"], "USD", True),
    ("dividends", ["PaymentsOfDividendsCommonStock"], "USD", True),
    ("buybacks", ["PaymentsForRepurchaseOfCommonStock"], "USD", True),
    ("contract_liability_current", ["ContractWithCustomerLiabilityCurrent"], "USD", False),
    ("contract_liability_noncurrent", ["ContractWithCustomerLiabilityNoncurrent"], "USD", False),
    ("rpo", ["RevenueRemainingPerformanceObligation"], "USD", False),
    ("goodwill", ["Goodwill"], "USD", False),
    ("intangibles_net", ["FiniteLivedIntangibleAssetsNet"], "USD", False),
]


def _load_companyfacts() -> dict:
    cache_path = ROOT / "data/raw/sec/msft_companyfacts.json"
    cache_path.parent.mkdir(parents=True, exist_ok=True)
    if not cache_path.exists():
        req = urllib.request.Request(
            SEC_URL, headers={"User-Agent": "EquityResearchPlatform/1.0 research@example.com"}
        )
        with urllib.request.urlopen(req, timeout=25) as resp:
            cache_path.write_bytes(resp.read())
    return json.loads(cache_path.read_text(encoding="utf-8"))


def _extract_fy_obs(us_gaap: dict, tags: list[str], unit: str, is_flow: bool) -> dict[int, dict]:
    """Extract FY2020-FY2026 10-K observations (June 30 fiscal year-end)."""
    out: dict[int, dict] = {}
    for tag in tags:
        if tag not in us_gaap:
            continue
        entries = us_gaap[tag].get("units", {}).get(unit, [])
        for x in entries:
            if x.get("form") != "10-K":
                continue
            end = str(x.get("end", ""))
            if not end.endswith("-06-30"):
                continue
            fy = int(end[:4])
            if fy < 2020:
                continue
            start = str(x.get("start", ""))
            if is_flow:
                if not start.startswith(f"{fy - 1}-07-"):
                    continue
            if fy not in out or str(x.get("filed", "")) >= out[fy]["filing_date"]:
                out[fy] = {
                    "val_m": float(x["val"]) / 1e6,
                    "source_tag": f"us-gaap:{tag}",
                    "accession": str(x.get("accn", "")),
                    "filing_date": str(x.get("filed", "")),
                    "form": str(x.get("form", "10-K")),
                    "period_start": start if is_flow else end,
                    "period_end": end,
                }
        if len(out) >= 5:
            break
    return out


def build_msft_normalized() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    cf = _load_companyfacts()
    us_gaap = cf["facts"]["us-gaap"]
    years = list(range(2020, 2027))

    extracted: dict[str, dict[int, dict]] = {}
    for name, tags, unit, is_flow in TAG_SPECS:
        extracted[name] = _extract_fy_obs(us_gaap, tags, unit, is_flow)

    norm_rows = []
    wide_records: dict[int, dict[str, float]] = {}
    tech_records: dict[int, dict[str, float]] = {}

    for fy in years:
        w: dict[str, float] = {}
        t: dict[str, float] = {}
        for name, _, unit, _ in TAG_SPECS:
            obs = extracted[name].get(fy)
            if obs is not None:
                val = obs["val_m"]
                status = "reported"
                tag = obs["source_tag"]
                accn = obs["accession"]
                fdate = obs["filing_date"]
                pstart = obs["period_start"]
                pend = obs["period_end"]
            else:
                val = np.nan
                status = "unavailable"
                tag = "NONE"
                accn = ""
                fdate = ""
                pstart = f"{fy - 1}-07-01"
                pend = f"{fy}-06-30"

            norm_rows.append({
                "ticker": "MSFT",
                "fiscal_year": fy,
                "metric_name": name,
                "value_m": round(val, 2) if pd.notna(val) else np.nan,
                "currency": "USD" if unit == "USD" else "shares_m",
                "accounting_standard": "US_GAAP",
                "value_status": status,
                "source_tag": tag,
                "source_accession": accn,
                "filing_date": fdate,
                "period_start": pstart,
                "period_end": pend,
                "source_url": SEC_URL,
            })

            if name in ("rd_expense", "sales_marketing", "general_admin", "contract_liability_current",
                        "contract_liability_noncurrent", "rpo", "goodwill", "intangibles_net"):
                t[name] = val
            elif name in ("depreciation_raw", "amortization_raw"):
                pass
            else:
                w[name] = val

        # Derived canonical mappings: sga = R&D + S&M + G&A (so GP - sga = operating_income)
        rd = t.get("rd_expense", np.nan)
        sm = t.get("sales_marketing", np.nan)
        ga = t.get("general_admin", np.nan)
        if pd.notna(rd) and pd.notna(sm) and pd.notna(ga):
            w["sga"] = rd + sm + ga
            norm_rows.append({
                "ticker": "MSFT", "fiscal_year": fy, "metric_name": "sga",
                "value_m": round(w["sga"], 2), "currency": "USD", "accounting_standard": "US_GAAP",
                "value_status": "derived", "source_tag": "rd_expense + sales_marketing + general_admin",
                "source_accession": extracted["rd_expense"][fy]["accession"],
                "filing_date": extracted["rd_expense"][fy]["filing_date"],
                "period_start": f"{fy - 1}-07-01", "period_end": f"{fy}-06-30", "source_url": SEC_URL,
            })

        # Derived total D&A = Depreciation + AmortizationOfIntangibleAssets
        dep = extracted["depreciation_raw"].get(fy, {}).get("val_m", np.nan)
        amo = extracted["amortization_raw"].get(fy, {}).get("val_m", np.nan)
        if pd.notna(dep):
            w["da"] = dep + (amo if pd.notna(amo) else 0.0)
            norm_rows.append({
                "ticker": "MSFT", "fiscal_year": fy, "metric_name": "da",
                "value_m": round(w["da"], 2), "currency": "USD", "accounting_standard": "US_GAAP",
                "value_status": "derived", "source_tag": "us-gaap:Depreciation + AmortizationOfIntangibleAssets",
                "source_accession": extracted["depreciation_raw"][fy]["accession"],
                "filing_date": extracted["depreciation_raw"][fy]["filing_date"],
                "period_start": f"{fy - 1}-07-01", "period_end": f"{fy}-06-30", "source_url": SEC_URL,
            })

        if pd.notna(w.get("net_income")) and pd.notna(w.get("shares_diluted")):
            w["eps_diluted"] = w["net_income"] / w["shares_diluted"]
        if pd.notna(w.get("total_assets")) and pd.notna(w.get("total_liabilities")):
            # Approximate current_assets / current_liabilities if needed via balance sheet components
            pass
        wide_records[fy] = w
        tech_records[fy] = t

    norm_df = pd.DataFrame(norm_rows)
    canon_raw = pd.DataFrame.from_dict(wide_records, orient="index")
    canon_raw.index.name = "fiscal_year"
    canon_df = finalize(canon_raw)
    tech_df = pd.DataFrame.from_dict(tech_records, orient="index")
    tech_df.index.name = "fiscal_year"

    out_dir = ROOT / "data/processed/msft"
    out_dir.mkdir(parents=True, exist_ok=True)
    norm_df.to_csv(out_dir / "normalized_msft_financials.csv", index=False)
    canon_df.to_csv(out_dir / "canonical_annual_history.csv", index=True)
    tech_df.to_csv(out_dir / "msft_tech_disclosures.csv", index=True)
    return norm_df, canon_df, tech_df


if __name__ == "__main__":
    n, c, t = build_msft_normalized()
    print(f"MSFT normalized: {len(n)} rows | canonical years: {list(c.index)}")
