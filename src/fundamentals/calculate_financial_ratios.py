"""
Financial ratio engineering for the Equity Research System.

Run from the project root:
    python -m src.fundamentals.calculate_financial_ratios

Input:
    data/processed/nike_normalized_financial_facts.csv

Outputs:
    data/processed/nike_financial_ratios.csv
    data/processed/nike_financial_ratios_annual.csv
    data/processed/nike_financial_ratios_quarterly.csv
    data/processed/nike_ratio_calculation_audit.csv

Ratio values are stored as decimals for percentage ratios:
    0.42 = 42%

Quarterly ROA, ROE, turnover and cash-conversion ratios are annualized by
multiplying the quarterly flow by 4. They are run-rate approximations, not
trailing-twelve-month ratios. Quarterly margins and balance-sheet ratios
are not annualized.
"""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "nike_normalized_financial_facts.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

BALANCE_METRICS = [
    "cash_and_equivalents",
    "accounts_receivable",
    "inventory",
    "current_assets",
    "current_liabilities",
    "total_assets",
    "shareholders_equity",
    "long_term_debt",
    "total_liabilities_and_equity",
]

FLOW_METRICS = [
    "revenue",
    "cost_of_revenue",
    "gross_profit",
    "selling_general_and_administrative",
    "net_income",
    "operating_cash_flow",
    "capital_expenditure",
]

RATIO_COLUMNS = [
    "ticker",
    "period_type",
    "fiscal_year",
    "fiscal_period",
    "period_start",
    "period_end",
    "ratio",
    "ratio_label",
    "ratio_value",
    "display_unit",
    "annualization_factor",
    "numerator_value",
    "denominator_value",
    "formula",
    "status",
    "notes",
]


def load_normalized_facts() -> pd.DataFrame:
    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Normalized facts not found: {INPUT_PATH}\n"
            "Run extraction and normalization first."
        )

    df = pd.read_csv(INPUT_PATH)

    required = {
        "ticker", "section", "metric", "unit", "value",
        "period_type", "fiscal_year", "fiscal_period",
        "period_start", "period_end",
    }
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Missing required input columns: {sorted(missing)}")

    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["fiscal_year"] = pd.to_numeric(df["fiscal_year"], errors="coerce")
    df["period_start"] = pd.to_datetime(df["period_start"], errors="coerce")
    df["period_end"] = pd.to_datetime(df["period_end"], errors="coerce")

    # This first ratio engine is built for USD-denominated statement values.
    return df[df["unit"] == "USD"].copy()


def make_statement_panel(df: pd.DataFrame, period_type: str) -> pd.DataFrame:
    subset = df[df["period_type"] == period_type].copy()
    if subset.empty:
        return pd.DataFrame()

    # Duration facts (income/cash flow) and instant facts (balance sheet)
    # can carry different fiscal_period labels for the same annual period:
    # e.g. FY versus Q4. Align them by fiscal year and period_end.
    index_cols = ["ticker", "period_type", "fiscal_year", "period_end"]
    panel = (
        subset.pivot_table(
            index=index_cols,
            columns="metric",
            values="value",
            aggfunc="last",
        )
        .reset_index()
    )

    period_info = (
        subset.groupby(index_cols, dropna=False)
        .agg(
            period_start=("period_start", "min"),
            source_fiscal_period=("fiscal_period", "first"),
        )
        .reset_index()
    )
    panel = panel.merge(period_info, on=index_cols, how="left")

    if period_type == "annual":
        panel["fiscal_period"] = "FY"
    else:
        panel["fiscal_period"] = panel["source_fiscal_period"].astype(str)

    panel = panel.drop(columns=["source_fiscal_period"])
    panel.columns.name = None
    return panel.sort_values(["ticker", "period_end"]).reset_index(drop=True)


def prior_balance_lookup(balance_panel: pd.DataFrame) -> dict:
    """
    Return prior-period balance sheet values keyed by current period identity.

    Annual ratios use the previous fiscal-year-end balance sheet.
    Quarterly ratios use the immediately preceding balance-sheet snapshot.
    Nike's FY year-end balance is represented as an annual Q4 observation,
    not a separate quarterly Q4 row, so quarterly Q1 must be allowed to use
    the preceding annual year-end snapshot.
    """
    if balance_panel.empty:
        return {}

    panel = balance_panel.copy()
    panel["fiscal_period"] = panel["fiscal_period"].astype(str)
    lookup = {}

    for ticker, ticker_group in panel.groupby("ticker"):
        annual_group = (
            ticker_group[ticker_group["period_type"] == "annual"]
            .sort_values("period_end")
            .reset_index(drop=True)
        )

        for idx, current in annual_group.iterrows():
            if idx == 0:
                continue
            previous = annual_group.iloc[idx - 1]
            if (
                pd.notna(current["fiscal_year"])
                and pd.notna(previous["fiscal_year"])
                and int(current["fiscal_year"]) - int(previous["fiscal_year"]) == 1
            ):
                key = (
                    ticker, "annual", int(current["fiscal_year"]),
                    str(current["fiscal_period"]),
                )
                lookup[key] = previous

        # For quarterly ratios, search all earlier balance-sheet snapshots.
        # The prior snapshot for Q1 is the prior fiscal year's annual Q4.
        for _, current in ticker_group[ticker_group["period_type"] == "quarterly"].iterrows():
            earlier = ticker_group[
                ticker_group["period_end"] < current["period_end"]
            ].sort_values("period_end")
            if earlier.empty:
                continue

            previous = earlier.iloc[-1]
            day_gap = (current["period_end"] - previous["period_end"]).days
            if 70 <= day_gap <= 110:
                key = (
                    ticker, "quarterly", int(current["fiscal_year"]),
                    str(current["fiscal_period"]),
                )
                lookup[key] = previous

    return lookup


def safe_ratio(numerator, denominator):
    if pd.isna(numerator) or pd.isna(denominator) or denominator == 0:
        return np.nan
    return numerator / denominator


def add_ratio(
    rows,
    current,
    *,
    ratio,
    label,
    numerator,
    denominator,
    formula,
    display_unit="x",
    annualization_factor=1,
    notes="",
):
    value = safe_ratio(numerator, denominator)
    if not pd.isna(value):
        value *= annualization_factor

    rows.append(
        {
            "ticker": current["ticker"],
            "period_type": current["period_type"],
            "fiscal_year": current["fiscal_year"],
            "fiscal_period": current["fiscal_period"],
            "period_start": current["period_start"],
            "period_end": current["period_end"],
            "ratio": ratio,
            "ratio_label": label,
            "ratio_value": value,
            "display_unit": display_unit,
            "annualization_factor": annualization_factor,
            "numerator_value": numerator,
            "denominator_value": denominator,
            "formula": formula,
            "status": "calculated" if not pd.isna(value) else "not_calculated_missing_or_zero_input",
            "notes": notes,
        }
    )


def build_ratios(flow_panel: pd.DataFrame, balance_panel: pd.DataFrame) -> pd.DataFrame:
    if flow_panel.empty:
        raise ValueError("No income statement / cash flow panel available.")

    prior_lookup = prior_balance_lookup(balance_panel)
    rows = []

    for _, current in flow_panel.iterrows():
        ticker = current["ticker"]
        period_type = current["period_type"]
        fy = int(current["fiscal_year"]) if pd.notna(current["fiscal_year"]) else None
        fp = str(current["fiscal_period"])

        key = (ticker, period_type, fy, fp)
        previous = prior_lookup.get(key)

        # Quarterly flow ratios such as ROA and turnover are annualized x4.
        # This is a simple run-rate convention, not a TTM calculation.
        flow_annualizer = 4 if period_type == "quarterly" else 1

        revenue = current.get("revenue", np.nan)
        cost = current.get("cost_of_revenue", np.nan)
        gross_profit = current.get("gross_profit", np.nan)
        sga = current.get("selling_general_and_administrative", np.nan)
        net_income = current.get("net_income", np.nan)
        ocf = current.get("operating_cash_flow", np.nan)
        capex = current.get("capital_expenditure", np.nan)

        # Operating income is explicitly derived, not represented as reported.
        operating_income = (
            gross_profit - sga
            if pd.notna(gross_profit) and pd.notna(sga)
            else np.nan
        )
        fcf = ocf - abs(capex) if pd.notna(ocf) and pd.notna(capex) else np.nan

        # Profitability margins.
        add_ratio(
            rows, current, ratio="gross_margin", label="Gross Margin",
            numerator=gross_profit, denominator=revenue,
            formula="gross_profit / revenue", display_unit="%",
        )
        add_ratio(
            rows, current, ratio="operating_margin", label="Derived Operating Margin",
            numerator=operating_income, denominator=revenue,
            formula="(gross_profit - selling_general_and_administrative) / revenue",
            display_unit="%",
            notes="Operating income is derived; it is not treated as a separately reported line item.",
        )
        add_ratio(
            rows, current, ratio="net_profit_margin", label="Net Profit Margin",
            numerator=net_income, denominator=revenue,
            formula="net_income / revenue", display_unit="%",
        )
        add_ratio(
            rows, current, ratio="fcf_margin", label="Free Cash Flow Margin",
            numerator=fcf, denominator=revenue,
            formula="(operating_cash_flow - abs(capital_expenditure)) / revenue",
            display_unit="%",
        )

        # Cash-flow quality.
        add_ratio(
            rows, current, ratio="cfo_to_net_income", label="Operating Cash Flow / Net Income",
            numerator=ocf, denominator=net_income,
            formula="operating_cash_flow / net_income",
            notes="Both numerator and denominator cover the same period; no annualization is required.",
        )
        add_ratio(
            rows, current, ratio="capex_to_cfo", label="Capital Expenditure / Operating Cash Flow",
            numerator=abs(capex), denominator=ocf,
            formula="abs(capital_expenditure) / operating_cash_flow",
            display_unit="%",
        )

        # Current-period balance sheet ratios use period-end balances.
        current_assets = current.get("current_assets", np.nan)
        current_liabilities = current.get("current_liabilities", np.nan)
        inventory = current.get("inventory", np.nan)
        cash = current.get("cash_and_equivalents", np.nan)
        receivables = current.get("accounts_receivable", np.nan)
        total_assets = current.get("total_assets", np.nan)
        equity = current.get("shareholders_equity", np.nan)
        long_term_debt = current.get("long_term_debt", np.nan)
        liabilities_equity = current.get("total_liabilities_and_equity", np.nan)

        add_ratio(
            rows, current, ratio="current_ratio", label="Current Ratio",
            numerator=current_assets, denominator=current_liabilities,
            formula="current_assets / current_liabilities",
        )
        quick_assets = (
            current_assets - inventory
            if pd.notna(current_assets) and pd.notna(inventory)
            else np.nan
        )
        add_ratio(
            rows, current, ratio="quick_ratio", label="Quick Ratio",
            numerator=quick_assets, denominator=current_liabilities,
            formula="(current_assets - inventory) / current_liabilities",
            notes="Uses current assets less inventory as a simplified quick-asset proxy.",
        )
        add_ratio(
            rows, current, ratio="cash_ratio", label="Cash Ratio",
            numerator=cash, denominator=current_liabilities,
            formula="cash_and_equivalents / current_liabilities",
        )
        add_ratio(
            rows, current, ratio="long_term_debt_to_equity", label="Long-Term Debt / Equity",
            numerator=long_term_debt, denominator=equity,
            formula="long_term_debt / shareholders_equity",
        )
        total_liabilities = (
            liabilities_equity - equity
            if pd.notna(liabilities_equity) and pd.notna(equity)
            else np.nan
        )
        add_ratio(
            rows, current, ratio="liabilities_to_assets", label="Total Liabilities / Assets",
            numerator=total_liabilities, denominator=total_assets,
            formula="(total_liabilities_and_equity - shareholders_equity) / total_assets",
            display_unit="%",
            notes="Total liabilities are derived from reported liabilities-and-equity less reported equity.",
        )

        # Average balance ratios require the immediately preceding balance sheet.
        if previous is not None:
            avg_assets = safe_average(previous.get("total_assets", np.nan), total_assets)
            avg_equity = safe_average(previous.get("shareholders_equity", np.nan), equity)
            avg_inventory = safe_average(previous.get("inventory", np.nan), inventory)
            avg_receivables = safe_average(previous.get("accounts_receivable", np.nan), receivables)

            add_ratio(
                rows, current, ratio="return_on_assets", label="Return on Average Assets",
                numerator=net_income, denominator=avg_assets,
                formula="net_income / average(total_assets_current, total_assets_prior)",
                display_unit="%", annualization_factor=flow_annualizer,
                notes="Uses consecutive period-end balances; quarterly values annualized x4, not TTM.",
            )
            add_ratio(
                rows, current, ratio="return_on_equity", label="Return on Average Equity",
                numerator=net_income, denominator=avg_equity,
                formula="net_income / average(shareholders_equity_current, shareholders_equity_prior)",
                display_unit="%", annualization_factor=flow_annualizer,
                notes="Uses consecutive period-end balances; quarterly values annualized x4, not TTM.",
            )
            add_ratio(
                rows, current, ratio="asset_turnover", label="Asset Turnover",
                numerator=revenue, denominator=avg_assets,
                formula="revenue / average(total_assets_current, total_assets_prior)",
                annualization_factor=flow_annualizer,
                notes="Quarterly values annualized x4, not TTM.",
            )
            add_ratio(
                rows, current, ratio="inventory_turnover", label="Inventory Turnover",
                numerator=cost, denominator=avg_inventory,
                formula="cost_of_revenue / average(inventory_current, inventory_prior)",
                annualization_factor=flow_annualizer,
                notes="Uses cost of revenue as COGS proxy; quarterly values annualized x4, not TTM.",
            )
            add_ratio(
                rows, current, ratio="receivables_turnover", label="Receivables Turnover",
                numerator=revenue, denominator=avg_receivables,
                formula="revenue / average(accounts_receivable_current, accounts_receivable_prior)",
                annualization_factor=flow_annualizer,
                notes="Quarterly values annualized x4, not TTM.",
            )

    result = pd.DataFrame(rows)
    if result.empty:
        return pd.DataFrame(columns=RATIO_COLUMNS)

    return result[RATIO_COLUMNS].sort_values(
        ["period_type", "period_end", "ratio"]
    ).reset_index(drop=True)


def safe_average(a, b):
    if pd.isna(a) or pd.isna(b):
        return np.nan
    return (a + b) / 2


def write_outputs(ratios: pd.DataFrame):
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    long_path = OUTPUT_DIR / "nike_financial_ratios.csv"
    annual_path = OUTPUT_DIR / "nike_financial_ratios_annual.csv"
    quarterly_path = OUTPUT_DIR / "nike_financial_ratios_quarterly.csv"
    audit_path = OUTPUT_DIR / "nike_ratio_calculation_audit.csv"

    ratios.to_csv(long_path, index=False)

    for period_type, path in [
        ("annual", annual_path),
        ("quarterly", quarterly_path),
    ]:
        subset = ratios[ratios["period_type"] == period_type].copy()
        if subset.empty:
            wide = pd.DataFrame()
        else:
            index_cols = [
                "ticker", "fiscal_year", "fiscal_period",
                "period_start", "period_end",
            ]
            wide = subset.pivot_table(
                index=index_cols,
                columns="ratio",
                values="ratio_value",
                aggfunc="last",
            ).reset_index()
            wide.columns.name = None
        wide.to_csv(path, index=False)

    audit = (
        ratios.groupby(["ratio", "ratio_label", "period_type", "status"], dropna=False)
        .agg(
            observations=("ratio_value", "count"),
            first_period=("period_end", "min"),
            last_period=("period_end", "max"),
            annualization_factor=("annualization_factor", "max"),
        )
        .reset_index()
        .sort_values(["ratio", "period_type"])
    )
    audit.to_csv(audit_path, index=False)

    print("\nFINANCIAL RATIO ENGINE")
    print("----------------------")
    print(f"Ratio observations: {len(ratios):,}")
    print("\nCalculated observations by period:")
    print(
        ratios.groupby(["period_type", "ratio"])["ratio_value"]
        .count()
        .unstack(fill_value=0)
        .to_string()
    )
    print("\nSaved:")
    print(f"- {long_path}")
    print(f"- {annual_path}")
    print(f"- {quarterly_path}")
    print(f"- {audit_path}")
    print(
        "\nNote: quarterly ROA, ROE and turnover are annualized by multiplying "
        "quarterly flows by 4. They are not TTM ratios. Same-period flow-to-flow "
        "ratios are not annualized."
    )


def main():
    facts = load_normalized_facts()

    flow_panel = make_statement_panel(facts, "annual")
    # Add quarterly flow panel separately, then combine both periodicities.
    annual_flow = flow_panel

    quarterly_flow = make_statement_panel(facts, "quarterly")
    flow_panel = pd.concat(
        [annual_flow, quarterly_flow],
        ignore_index=True,
        sort=False,
    )

    annual_balance = make_statement_panel(facts, "annual")
    quarterly_balance = make_statement_panel(facts, "quarterly")
    balance_panel = pd.concat(
        [annual_balance, quarterly_balance],
        ignore_index=True,
        sort=False,
    )

    ratios = build_ratios(flow_panel, balance_panel)
    write_outputs(ratios)


if __name__ == "__main__":
    main()
