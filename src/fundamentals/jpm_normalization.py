"""
JPMorgan Chase & Co. (JPM, CIK 0000019617) SEC EDGAR Banking Normalization Adapter.

Ingests official SEC EDGAR CompanyFacts JSON (data/raw/sec/jpm_companyfacts.json)
for FY2022-FY2025 (complete ASC 326 loan-book coverage) and produces:
  1) data/processed/jpm/normalized_jpm_financials.csv (full SEC XBRL provenance)
  2) data/processed/jpm/jpm_banking_history.csv (USD millions)

Explicitly marks CET1 & Risk-Weighted Assets unavailable when absent from
flattened SEC CompanyFacts JSON (never fabricates regulatory ratios).
"""
from __future__ import annotations

import json
import sys
import urllib.request
from pathlib import Path
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
CIK = "0000019617"
SEC_URL = f"https://data.sec.gov/api/xbrl/companyfacts/CIK{CIK}.json"

TAG_SPECS: list[tuple[str, list[str], str, bool]] = [
    ("interest_income", ["InterestIncomeOperating"], "USD", True),
    ("interest_expense", ["InterestExpense"], "USD", True),
    ("net_interest_income", ["InterestIncomeExpenseNet"], "USD", True),
    ("non_interest_income", ["NoninterestIncome"], "USD", True),
    ("non_interest_expense", ["NoninterestExpense"], "USD", True),
    ("provision_for_credit_losses", ["ProvisionForLoanLeaseAndOtherLosses"], "USD", True),
    ("net_income", ["NetIncomeLoss"], "USD", True),
    ("net_income_common", ["NetIncomeLossAvailableToCommonStockholdersBasic"], "USD", True),
    ("total_assets", ["Assets"], "USD", False),
    ("loans_net", ["FinancingReceivableExcludingAccruedInterestAfterAllowanceForCreditLoss"], "USD", False),
    ("loans_gross", ["FinancingReceivableExcludingAccruedInterestBeforeAllowanceForCreditLoss"], "USD", False),
    ("allowance_for_credit_losses", ["FinancingReceivableAllowanceForCreditLossExcludingAccruedInterest"], "USD", False),
    ("deposits", ["Deposits"], "USD", False),
    ("stockholders_equity", ["StockholdersEquity"], "USD", False),
    ("preferred_equity", ["PreferredStockIncludingAdditionalPaidInCapitalNetOfDiscount", "PreferredStockLiquidationPreferenceValue"], "USD", False),
    ("goodwill", ["Goodwill"], "USD", False),
    ("intangibles", ["IndefiniteLivedIntangibleAssetsExcludingGoodwill"], "USD", False),
    ("shares_diluted", ["WeightedAverageNumberOfDilutedSharesOutstanding"], "shares", True),
    ("shares_ending", ["CommonStockSharesOutstanding"], "shares", False),
]


def _load_cf() -> dict:
    p = ROOT / "data/raw/sec/jpm_companyfacts.json"
    p.parent.mkdir(parents=True, exist_ok=True)
    if not p.exists():
        req = urllib.request.Request(SEC_URL, headers={"User-Agent": "EquityResearchPlatform/1.0 research@example.com"})
        with urllib.request.urlopen(req, timeout=25) as r:
            p.write_bytes(r.read())
    return json.loads(p.read_text(encoding="utf-8"))


def _extract_fy(ug: dict, tags: list[str], unit: str, is_flow: bool) -> dict[int, dict]:
    out: dict[int, dict] = {}
    for tag in tags:
        if tag not in ug:
            continue
        for x in ug[tag].get("units", {}).get(unit, []):
            if x.get("form") != "10-K":
                continue
            end = str(x.get("end", ""))
            if not end.endswith("-12-31"):
                continue
            fy = int(end[:4])
            if fy < 2022:
                continue
            start = str(x.get("start", ""))
            if is_flow and not start.startswith(f"{fy}-01-"):
                continue
            if fy not in out or str(x.get("filed", "")) >= out[fy]["filing_date"]:
                out[fy] = {
                    "val_m": float(x["val"]) / 1e6,
                    "source_tag": f"us-gaap:{tag}",
                    "accession": str(x.get("accn", "")),
                    "filing_date": str(x.get("filed", "")),
                    "period_start": start if is_flow else end,
                    "period_end": end,
                }
        if len(out) >= 3:
            break
    return out


def build_jpm_normalized() -> tuple[pd.DataFrame, pd.DataFrame]:
    cf = _load_cf()
    ug = cf["facts"]["us-gaap"]
    years = [2022, 2023, 2024, 2025]

    extracted = {name: _extract_fy(ug, tags, unit, is_flow) for name, tags, unit, is_flow in TAG_SPECS}
    norm_rows = []
    wide_rows: dict[int, dict[str, float]] = {}

    for fy in years:
        w: dict[str, float] = {}
        for name, _, unit, _ in TAG_SPECS:
            obs = extracted[name].get(fy)
            if obs is not None:
                val, status, tag, accn, fdate = obs["val_m"], "reported", obs["source_tag"], obs["accession"], obs["filing_date"]
                ps, pe = obs["period_start"], obs["period_end"]
            else:
                val, status, tag, accn, fdate = np.nan, "unavailable", "NONE", "", ""
                ps, pe = f"{fy}-01-01", f"{fy}-12-31"

            norm_rows.append({
                "ticker": "JPM", "fiscal_year": fy, "metric_name": name,
                "value_m": round(val, 2) if pd.notna(val) else np.nan,
                "currency": "USD" if unit == "USD" else "shares_m",
                "accounting_standard": "US_GAAP_BANK", "value_status": status,
                "source_tag": tag, "source_accession": accn, "filing_date": fdate,
                "period_start": ps, "period_end": pe, "source_url": SEC_URL,
            })
            w[name] = val

        # Derive interest_expense = interest_income - net_interest_income if InterestExpense tag absent
        if pd.isna(w.get("interest_expense")) and pd.notna(w.get("interest_income")) and pd.notna(w.get("net_interest_income")):
            w["interest_expense"] = w["interest_income"] - w["net_interest_income"]
            norm_rows.append({
                "ticker": "JPM", "fiscal_year": fy, "metric_name": "interest_expense",
                "value_m": round(w["interest_expense"], 2), "currency": "USD",
                "accounting_standard": "US_GAAP_BANK", "value_status": "derived",
                "source_tag": "InterestIncomeOperating - InterestIncomeExpenseNet",
                "source_accession": extracted["net_interest_income"][fy]["accession"],
                "filing_date": extracted["net_interest_income"][fy]["filing_date"],
                "period_start": f"{fy}-01-01", "period_end": f"{fy}-12-31", "source_url": SEC_URL,
            })

        # Derive common_equity & tangible_common_equity
        pref = w.get("preferred_equity", 0.0) if pd.notna(w.get("preferred_equity")) else 0.0
        w["common_equity"] = w["stockholders_equity"] - pref
        intang = w.get("intangibles", 0.0) if pd.notna(w.get("intangibles")) else 0.0
        gw = w.get("goodwill", 0.0) if pd.notna(w.get("goodwill")) else 0.0
        w["tangible_common_equity"] = w["common_equity"] - gw - intang

        for dname, dval, dtag in [
            ("common_equity", w["common_equity"], "StockholdersEquity - PreferredStock"),
            ("tangible_common_equity", w["tangible_common_equity"], "CommonEquity - Goodwill - Intangibles"),
        ]:
            norm_rows.append({
                "ticker": "JPM", "fiscal_year": fy, "metric_name": dname,
                "value_m": round(dval, 2), "currency": "USD", "accounting_standard": "US_GAAP_BANK",
                "value_status": "derived", "source_tag": dtag,
                "source_accession": extracted["stockholders_equity"][fy]["accession"],
                "filing_date": extracted["stockholders_equity"][fy]["filing_date"],
                "period_start": f"{fy}-12-31", "period_end": f"{fy}-12-31", "source_url": SEC_URL,
            })

        # Explicitly mark CET1 & RWA unavailable in CompanyFacts JSON
        for reg_col in ("cet1_capital", "risk_weighted_assets", "cet1_ratio"):
            w[reg_col] = np.nan
            norm_rows.append({
                "ticker": "JPM", "fiscal_year": fy, "metric_name": reg_col,
                "value_m": np.nan, "currency": "ratio_or_USD", "accounting_standard": "US_GAAP_BANK",
                "value_status": "unavailable_in_companyfacts_json", "source_tag": "NONE (requires FR Y-9C / 10-K Cap. Note)",
                "source_accession": "", "filing_date": "", "period_start": f"{fy}-12-31", "period_end": f"{fy}-12-31", "source_url": SEC_URL,
            })

        wide_rows[fy] = w

    norm_df = pd.DataFrame(norm_rows)
    hist_df = pd.DataFrame.from_dict(wide_rows, orient="index")
    hist_df.index.name = "fiscal_year"

    out_dir = ROOT / "data/processed/jpm"
    out_dir.mkdir(parents=True, exist_ok=True)
    norm_df.to_csv(out_dir / "normalized_jpm_financials.csv", index=False)
    hist_df.to_csv(out_dir / "jpm_banking_history.csv", index=True)
    return norm_df, hist_df


if __name__ == "__main__":
    n, h = build_jpm_normalized()
    print(f"JPM normalized: {len(n)} rows | years: {list(h.index)}")
