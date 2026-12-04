"""
THE DATA CONTRACT between your SEC pipeline and every module in this package.

* One DataFrame per company, one row per fiscal year, index = fiscal year (int).
* Units: USD millions for money, millions for share counts. Convert in the adapter, not here.
* All flows are positive numbers by convention: capex, dividends, buybacks are stored as
  positive outflows (finalize() enforces abs()). Interest expense is positive = cost.
* Column names below are CANONICAL. Your own metric names are mapped to them in adapters.py.
"""
from __future__ import annotations
import re
import numpy as np
import pandas as pd

CANONICAL_COLUMNS = [
    # income statement
    "revenue", "cost_of_revenue", "gross_profit", "sga", "operating_income",
    "interest_expense", "interest_income", "pretax_income", "tax_expense",
    "net_income", "eps_diluted", "shares_diluted",
    # balance sheet
    "cash", "short_term_investments", "receivables", "inventory", "current_assets",
    "ppe_net", "total_assets", "accounts_payable", "current_liabilities",
    "current_debt", "long_term_debt", "lease_liabilities", "total_liabilities", "equity",
    # cash flow
    "cfo", "capex", "da", "sbc", "dividends", "buybacks",
]

# Without these the three-statement forecast cannot be built.
REQUIRED_FOR_FORECAST = [
    "revenue", "cost_of_revenue", "sga", "net_income", "cash", "receivables", "inventory",
    "ppe_net", "total_assets", "accounts_payable", "long_term_debt", "equity",
    "cfo", "capex", "da",
]

# Missing optional items are treated as zero (and reported by finalize()).
OPTIONAL_ZERO = [
    "short_term_investments", "current_debt", "lease_liabilities", "dividends",
    "buybacks", "sbc", "interest_expense", "interest_income",
]

# alias lists are written in normalised form (lowercase, alphanumerics only)
ALIASES = {
    "revenue": ["revenue", "revenues", "sales", "totalrevenue", "netsales", "salesrevenuenet",
                "revenuefromcontractwithcustomerexcludingassessedtax"],
    "cost_of_revenue": ["costofrevenue", "costofgoodssold", "costofgoodsandservicessold", "cogs"],
    "gross_profit": ["grossprofit"],
    "sga": ["sga", "sellinggeneralandadministrativeexpense", "sellinggeneraladministrative"],
    "operating_income": ["operatingincome", "operatingincomeloss", "ebit"],
    "interest_expense": ["interestexpense"],
    "interest_income": ["interestincome", "investmentincomeinterest"],
    "pretax_income": ["pretaxincome", "incomebeforetax", "incomebeforeincometaxes"],
    "tax_expense": ["taxexpense", "incometaxexpensebenefit", "incometaxexpense"],
    "net_income": ["netincome", "netincomeloss"],
    "eps_diluted": ["epsdiluted", "dilutedeps", "earningspersharediluted"],
    "shares_diluted": ["shares_diluted", "sharesdiluted", "dilutedshares",
                       "weightedaveragenumberofdilutedsharesoutstanding"],
    "cash": ["cash", "cashandcashequivalents", "cashandcashequivalentsatcarryingvalue"],
    "short_term_investments": ["shortterminvestments", "shortterminvestment"],
    "receivables": ["receivables", "accountsreceivable", "accountsreceivablenetcurrent"],
    "inventory": ["inventory", "inventories", "inventorynet"],
    "current_assets": ["currentassets", "assetscurrent"],
    "ppe_net": ["ppenet", "propertyplantandequipmentnet", "ppe"],
    "total_assets": ["totalassets", "assets"],
    "accounts_payable": ["accountspayable", "accountspayablecurrent"],
    "current_liabilities": ["currentliabilities", "liabilitiescurrent"],
    "current_debt": ["currentdebt", "notespayable", "longtermdebtcurrent", "shorttermdebt"],
    "long_term_debt": ["longtermdebt", "longtermdebtnoncurrent"],
    "lease_liabilities": ["leaseliabilities", "operatingleaseliabilities"],
    "total_liabilities": ["totalliabilities", "liabilities"],
    "equity": ["equity", "shareholdersequity", "stockholdersequity", "totalequity"],
    "cfo": ["cfo", "operatingcashflow", "netcashprovidedbyoperatingactivities"],
    "capex": ["capex", "capitalexpenditure", "paymentstoacquirepropertyplantandequipment"],
    "da": ["da", "depreciationandamortization", "depreciationamortization",
           "depreciationdepletionandamortization"],
    "sbc": ["sbc", "stockbasedcompensation", "sharebasedcompensation"],
    "dividends": ["dividends", "dividendspaid", "paymentsofdividends"],
    "buybacks": ["buybacks", "sharerepurchases", "paymentsforrepurchaseofcommonstock"],
}


def normalise_name(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(s).lower())


def build_reverse_alias(extra: dict | None = None) -> dict:
    rev = {}
    for canon, names in ALIASES.items():
        rev[normalise_name(canon)] = canon
        for n in names:
            rev[normalise_name(n)] = canon
    for k, v in (extra or {}).items():  # your own overrides win
        rev[normalise_name(k)] = v
    return rev


def validate_for_forecast(df: pd.DataFrame) -> list[str]:
    """Return list of missing required columns (empty list = OK)."""
    return [c for c in REQUIRED_FOR_FORECAST if c not in df.columns or df[c].isna().all()]


def finalize(df: pd.DataFrame, verbose: bool = True) -> pd.DataFrame:
    """Derive missing identities, enforce sign conventions, zero-fill optional items."""
    d = df.sort_index().copy()
    d.index = d.index.astype(int)
    notes = []
    if "gross_profit" not in d or d["gross_profit"].isna().all():
        d["gross_profit"] = d["revenue"] - d["cost_of_revenue"]
        notes.append("gross_profit derived = revenue - cost_of_revenue")
    if "operating_income" not in d or d["operating_income"].isna().all():
        d["operating_income"] = d["gross_profit"] - d["sga"]
        notes.append("operating_income derived = gross_profit - sga (excludes other operating items)")
    if "total_liabilities" not in d or d["total_liabilities"].isna().all():
        d["total_liabilities"] = d["total_assets"] - d["equity"]
        notes.append("total_liabilities derived = total_assets - equity")
    for c in OPTIONAL_ZERO:
        if c not in d.columns:
            d[c] = 0.0
            notes.append(f"{c} missing -> 0")
        else:
            d[c] = d[c].fillna(0.0)
    for c in ("capex", "dividends", "buybacks", "interest_expense"):
        if c in d.columns:
            d[c] = d[c].abs()
    if verbose and notes:
        print("[finalize] " + "; ".join(notes))
    return d
