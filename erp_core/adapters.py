"""Company-data adapter for the SEC normalization pipeline.

This is the only module that knows the user's normalized CSV and CompanyFacts layouts.
Canonical output: one row per fiscal year, USD millions, fiscal-year integer index.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Iterable

import numpy as np
import pandas as pd

from .schema import finalize

ROOT = Path(__file__).resolve().parents[1]

# Metrics in the normalized facts file that are annual duration flows (FY row).
FLOW_METRICS = {
    "revenue", "cost_of_revenue", "gross_profit",
    "selling_general_and_administrative", "income_before_tax", "income_tax",
    "net_income", "operating_cash_flow", "capital_expenditure",
    "depreciation_amortization", "stock_based_compensation",
    "eps_diluted", "eps_basic",
}

# Metrics in the normalized facts file that are year-end balance-sheet stocks (Q4 row).
STOCK_METRICS = {
    "cash_and_equivalents", "accounts_receivable", "inventory", "current_assets",
    "current_liabilities", "accounts_payable", "long_term_debt", "shareholders_equity", "total_assets",
}

METRIC_MAP = {
    "revenue": "revenue",
    "cost_of_revenue": "cost_of_revenue",
    "gross_profit": "gross_profit",
    "selling_general_and_administrative": "sga",
    "income_before_tax": "pretax_income",
    "income_tax": "tax_expense",
    "net_income": "net_income",
    "eps_diluted": "eps_diluted",
    "operating_cash_flow": "cfo",
    "capital_expenditure": "capex",
    "depreciation_amortization": "da",
    "stock_based_compensation": "sbc",
    "cash_and_equivalents": "cash",
    "accounts_receivable": "receivables",
    "inventory": "inventory",
    "current_assets": "current_assets",
    "current_liabilities": "current_liabilities",
    "accounts_payable": "accounts_payable",
    "long_term_debt": "long_term_debt",
    "shareholders_equity": "equity",
    "total_assets": "total_assets",
}

# Supplemental SEC CompanyFacts concepts absent from the normalized CSV.
# Values are selected from the same filing accession as that year's normalized facts,
# preventing a later comparative filing from silently changing the chosen vintage.
SUPPLEMENTAL_TAGS = {
    "ppe_net": ("PropertyPlantAndEquipmentNet", "USD", "instant"),
    "short_term_investments": (("ShortTermInvestments", "DebtSecuritiesAvailableForSaleExcludingAccruedInterestCurrent"), "USD", "instant"),
    "current_debt": ("LongTermDebtCurrent", "USD", "instant"),
    "lease_liabilities": ("OperatingLeaseLiability", "USD", "instant"),
    "dividends": ("PaymentsOfDividendsCommonStock", "USD", "duration"),
    "buybacks": ("PaymentsForRepurchaseOfCommonStock", "USD", "duration"),
    "shares_diluted": ("WeightedAverageNumberOfDilutedSharesOutstanding", "shares", "duration"),
    "interest_income": ("InvestmentIncomeInterest", "USD", "duration"),
    "interest_expense": ("InterestPaidNet", "USD", "duration"),
}


def _read_csv(path: Path) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required normalized financial facts file not found: {path}")
    d = pd.read_csv(path)
    required = {"ticker", "metric", "value", "fiscal_year", "fiscal_period", "period_type", "period_end", "accession_number"}
    missing = required - set(d.columns)
    if missing:
        raise ValueError(f"Normalized facts file is missing columns: {sorted(missing)}")
    d["fiscal_year"] = pd.to_numeric(d["fiscal_year"], errors="coerce")
    d["value"] = pd.to_numeric(d["value"], errors="coerce")
    d["filed_date"] = pd.to_datetime(d.get("filed_date"), errors="coerce")
    return d


def _load_companyfacts(path: Path) -> dict | None:
    if not path.exists():
        return None
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def _supplement_value(companyfacts: dict | None, tag: str | tuple[str, ...] | list[str], unit: str, kind: str,
                      accession: str | None, period_end: str, period_start: str | None,
                      filed_cutoff: pd.Timestamp | None = None) -> float | None:
    if not companyfacts:
        return None
    facts = companyfacts.get("facts", {}).get("us-gaap", {})
    tags = [tag] if isinstance(tag, str) else list(tag)
    for t in tags:
        concept = facts.get(t)
        if not concept:
            continue
        rows = concept.get("units", {}).get(unit, [])
        end = str(period_end)[:10]
        start = str(period_start)[:10] if period_start and pd.notna(period_start) else None
        matches = []
        for row in rows:
            if accession is not None and str(row.get("accn", "")) != str(accession):
                continue
            if filed_cutoff is not None and pd.to_datetime(row.get("filed"), errors="coerce") > filed_cutoff:
                continue
            if str(row.get("end", ""))[:10] != end:
                continue
            if kind == "duration":
                if not start or str(row.get("start", ""))[:10] != start:
                    continue
            elif row.get("start"):
                continue
            matches.append(row)
        if matches:
            matches.sort(key=lambda x: (x.get("filed", ""), x.get("fy", 0)))
            return float(matches[-1]["val"])
    return None


def get_statement(ticker: str, frequency: str = "annual", basis: str = "latest",
                  as_of: str | pd.Timestamp | None = None,
                  root: str | Path | None = None) -> pd.DataFrame:
    """Return canonical annual financial statements for a ticker.

    `basis='latest'` uses the latest normalized basis in the supplied facts file.
    `as_of` requires the vintage-aware normalized observation history file and selects
    the latest observation available on or before that date. This is not a backtest-safe
    API for other bases: `original` is deliberately rejected rather than guessed.
    """
    if frequency.lower() not in {"annual", "a"}:
        raise NotImplementedError("This adapter currently exposes annual statements only.")
    if basis.lower() != "latest":
        raise NotImplementedError("Only basis='latest' is available in this adapter; original basis is not inferred.")

    project_root = Path(root).resolve() if root else ROOT
    ticker = ticker.upper()
    processed = project_root / "data" / "processed"
    raw = project_root / "data" / "raw"
    # Existing project uses the company slug "nike" rather than ticker "nke".
    slug = {"NKE": "nike"}.get(ticker, ticker.lower())
    facts_path = processed / f"{slug}_normalized_financial_facts.csv"
    history_path = processed / f"{slug}_normalized_observation_history.csv"
    source_path = history_path if as_of is not None else facts_path
    d = _read_csv(source_path)
    d = d[d["ticker"].astype(str).str.upper() == ticker].copy()

    if as_of is not None:
        if "available_date" not in d.columns:
            raise ValueError(f"{history_path} does not contain available_date; rebuild vintage history first.")
        cutoff = pd.Timestamp(as_of)
        d["available_date"] = pd.to_datetime(d["available_date"], errors="coerce")
        d = d[d["available_date"] <= cutoff]
        if d.empty:
            raise ValueError(f"No {ticker} observations were available by {cutoff.date()}.")
        # Keep the latest available vintage for each economic metric-period.
        d = d.sort_values(["available_date", "filed_date"], na_position="first")
        d = d.drop_duplicates(["metric", "fiscal_year", "fiscal_period"], keep="last")

    flows = d[d["metric"].isin(FLOW_METRICS) & d["fiscal_period"].eq("FY")].copy()
    stocks = d[d["metric"].isin(STOCK_METRICS) & d["fiscal_period"].eq("Q4")].copy()
    selected = pd.concat([flows, stocks], ignore_index=True)
    selected = selected[selected["fiscal_year"].notna()]

    # Each metric/year must have exactly one selected observation after vintage filtering.
    dup = selected.duplicated(["fiscal_year", "metric"], keep=False)
    if dup.any():
        example = selected.loc[dup, ["fiscal_year", "metric", "period_end", "accession_number"]].head(12)
        raise ValueError("Ambiguous annual metric observations after selection:\n" + example.to_string(index=False))

    wide = selected.pivot(index="fiscal_year", columns="metric", values="value")
    wide.index = wide.index.astype(int)
    wide.index.name = "fiscal_year"
    wide = wide.rename(columns=METRIC_MAP)

    # Convert normalized monetary values to USD millions first. EPS remains USD/share.
    for col in wide.columns:
        if col not in {"eps_diluted", "eps_basic"}:
            wide[col] = pd.to_numeric(wide[col], errors="coerce") / 1e6

    # Pull supplementary concepts from the corresponding FY (duration) or Q4 (instant)
    # source accession. This matters because the latest 10-Q can carry comparative balance
    # sheet facts, while annual cash-flow facts remain in the 10-K accession.
    companyfacts_path = raw / f"{slug}_companyfacts.json"
    companyfacts = _load_companyfacts(companyfacts_path)
    if companyfacts:
        for canonical, (tag, unit, kind) in SUPPLEMENTAL_TAGS.items():
            source_rows = flows if kind == "duration" else stocks
            vals = {}
            for year, group in source_rows.groupby("fiscal_year"):
                row = group.sort_values("filed_date").iloc[-1]
                value = _supplement_value(
                    companyfacts, tag, unit, kind,
                    None, str(row["period_end"]),
                    row.get("period_start") if kind == "duration" else None,
                    filed_cutoff=pd.Timestamp(as_of) if as_of is not None else None,
                )
                if value is not None:
                    vals[int(year)] = value / 1e6
            if vals:
                wide[canonical] = pd.Series(vals, dtype=float)

    # Preserve sign conventions: capex/dividends/buybacks are positive outflows.
    for col in ("capex", "dividends", "buybacks"):
        if col in wide:
            wide[col] = wide[col].abs()

    # Canonical finalization derives gross profit / EBIT / total liabilities when absent,
    # and fills explicitly optional fields with zero. Required PPE is never fabricated.
    return finalize(wide, verbose=True)


def load_company_annual(ticker: str = "NKE", basis: str = "latest",
                        as_of: str | pd.Timestamp | None = None,
                        root: str | Path | None = None, **kwargs) -> pd.DataFrame:
    """Compatibility entry point used by erp_core runners; delegates to get_statement()."""
    return get_statement(ticker, "annual", basis=basis, as_of=as_of, root=root)
