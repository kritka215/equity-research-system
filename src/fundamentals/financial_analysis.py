"""
Financial performance analysis: DuPont, growth and working-capital diagnostics.

Run from the project root:
    python -m src.fundamentals.financial_analysis

Inputs:
    data/processed/nike_normalized_financial_facts.csv
    data/processed/nike_financial_ratios_annual.csv
    data/processed/nike_financial_ratios_quarterly.csv

Outputs:
    data/processed/nike_dupont_analysis.csv
    data/processed/nike_growth_analysis.csv
    data/processed/nike_working_capital_analysis.csv
    data/processed/nike_cash_flow_quality_analysis.csv
    data/processed/nike_financial_analysis_summary.csv

Important conventions:
- ROE is decomposed using net margin * asset turnover * equity multiplier.
- Annual DuPont uses annual income-statement flows and average balance-sheet values.
- Quarterly DuPont is not calculated here; the quarterly ratio engine's annualized
  run rates are not a substitute for a trailing-twelve-month DuPont analysis.
- DSO, inventory days and payable days use 365 days for annual data.
- Quarterly working-capital days are annualized using 365 / quarter_days.
- Payables turnover uses cost of revenue as a proxy for purchases because
  purchases data is not currently extracted. This is explicitly flagged.
- Growth rates are calculated only where the prior-year denominator is nonzero.
"""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = PROJECT_ROOT / "data" / "processed"

FACTS_PATH = DATA_DIR / "nike_normalized_financial_facts.csv"
ANNUAL_RATIOS_PATH = DATA_DIR / "nike_financial_ratios_annual.csv"
QUARTERLY_RATIOS_PATH = DATA_DIR / "nike_financial_ratios_quarterly.csv"

OUTPUTS = {
    "dupont": DATA_DIR / "nike_dupont_analysis.csv",
    "growth": DATA_DIR / "nike_growth_analysis.csv",
    "working_capital": DATA_DIR / "nike_working_capital_analysis.csv",
    "cash_flow": DATA_DIR / "nike_cash_flow_quality_analysis.csv",
    "summary": DATA_DIR / "nike_financial_analysis_summary.csv",
}


def read_csv_required(path: Path, required_columns: set[str]) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Required input not found: {path}")

    df = pd.read_csv(path)
    missing = required_columns.difference(df.columns)
    if missing:
        raise ValueError(f"{path.name} is missing columns: {sorted(missing)}")
    return df


def load_inputs():
    facts = read_csv_required(
        FACTS_PATH,
        {
            "ticker", "section", "metric", "unit", "value",
            "period_type", "fiscal_year", "fiscal_period",
            "period_start", "period_end",
        },
    )
    annual_ratios = read_csv_required(
        ANNUAL_RATIOS_PATH,
        {"ticker", "fiscal_year"},
    )
    quarterly_ratios = read_csv_required(
        QUARTERLY_RATIOS_PATH,
        {"ticker", "fiscal_year", "fiscal_period"},
    )

    facts["value"] = pd.to_numeric(facts["value"], errors="coerce")
    facts["fiscal_year"] = pd.to_numeric(facts["fiscal_year"], errors="coerce")
    facts["period_start"] = pd.to_datetime(facts["period_start"], errors="coerce")
    facts["period_end"] = pd.to_datetime(facts["period_end"], errors="coerce")

    annual_ratios["fiscal_year"] = pd.to_numeric(
        annual_ratios["fiscal_year"], errors="coerce"
    )
    quarterly_ratios["fiscal_year"] = pd.to_numeric(
        quarterly_ratios["fiscal_year"], errors="coerce"
    )

    return facts, annual_ratios, quarterly_ratios


def make_panel(facts: pd.DataFrame, section: str, period_type: str) -> pd.DataFrame:
    subset = facts[
        (facts["section"] == section)
        & (facts["period_type"] == period_type)
        & (facts["unit"] == "USD")
    ].copy()

    if subset.empty:
        return pd.DataFrame()

    index_cols = ["ticker", "fiscal_year", "period_end"]
    panel = subset.pivot_table(
        index=index_cols,
        columns="metric",
        values="value",
        aggfunc="last",
    ).reset_index()
    panel.columns.name = None
    panel["fiscal_year"] = pd.to_numeric(panel["fiscal_year"], errors="coerce")
    panel["period_end"] = pd.to_datetime(panel["period_end"], errors="coerce")
    return panel.sort_values(["ticker", "period_end"]).reset_index(drop=True)


def safe_divide(numerator, denominator):
    if pd.isna(numerator) or pd.isna(denominator) or denominator == 0:
        return np.nan
    return numerator / denominator


def prior_annual_balance(balance_panel: pd.DataFrame) -> pd.DataFrame:
    if balance_panel.empty:
        return balance_panel.copy()

    result = balance_panel.copy().sort_values(["ticker", "fiscal_year"])
    metrics = [
        "total_assets",
        "shareholders_equity",
        "inventory",
        "accounts_receivable",
        "accounts_payable",
    ]
    for metric in metrics:
        if metric in result.columns:
            result[f"prior_{metric}"] = result.groupby("ticker")[metric].shift(1)
    result["prior_fiscal_year"] = result.groupby("ticker")["fiscal_year"].shift(1)
    return result


def build_dupont(annual_income: pd.DataFrame, annual_balance: pd.DataFrame) -> pd.DataFrame:
    income = make_panel_from_frame(annual_income)
    balance = prior_annual_balance(annual_balance)

    merged = income.merge(
        balance,
        on=["ticker", "fiscal_year"],
        how="inner",
        suffixes=("_income", "_balance"),
    )

    rows = []
    for _, row in merged.iterrows():
        if pd.isna(row.get("prior_fiscal_year")):
            continue
        if int(row["fiscal_year"]) - int(row["prior_fiscal_year"]) != 1:
            continue

        revenue = row.get("revenue", np.nan)
        net_income = row.get("net_income", np.nan)
        assets_current = row.get("total_assets", np.nan)
        assets_prior = row.get("prior_total_assets", np.nan)
        equity_current = row.get("shareholders_equity", np.nan)
        equity_prior = row.get("prior_shareholders_equity", np.nan)

        avg_assets = (
            (assets_current + assets_prior) / 2
            if pd.notna(assets_current) and pd.notna(assets_prior)
            else np.nan
        )
        avg_equity = (
            (equity_current + equity_prior) / 2
            if pd.notna(equity_current) and pd.notna(equity_prior)
            else np.nan
        )

        net_margin = safe_divide(net_income, revenue)
        asset_turnover = safe_divide(revenue, avg_assets)
        equity_multiplier = safe_divide(avg_assets, avg_equity)

        dupont_roe = (
            net_margin * asset_turnover * equity_multiplier
            if all(pd.notna(x) for x in [net_margin, asset_turnover, equity_multiplier])
            else np.nan
        )
        direct_roe = safe_divide(net_income, avg_equity)
        difference = (
            dupont_roe - direct_roe
            if pd.notna(dupont_roe) and pd.notna(direct_roe)
            else np.nan
        )

        rows.append(
            {
                "ticker": row["ticker"],
                "fiscal_year": int(row["fiscal_year"]),
                "revenue": revenue,
                "net_income": net_income,
                "average_total_assets": avg_assets,
                "average_shareholders_equity": avg_equity,
                "net_profit_margin": net_margin,
                "asset_turnover": asset_turnover,
                "equity_multiplier": equity_multiplier,
                "dupont_roe": dupont_roe,
                "direct_roe": direct_roe,
                "reconciliation_difference": difference,
                "status": (
                    "PASS"
                    if pd.notna(difference) and abs(difference) < 1e-10
                    else "REVIEW"
                ),
                "formula": "net_profit_margin * asset_turnover * equity_multiplier",
            }
        )

    return pd.DataFrame(rows)


def make_panel_from_frame(frame: pd.DataFrame) -> pd.DataFrame:
    # annual_income and annual_balance are already one row per fiscal year.
    return frame.copy()


def build_growth_analysis(annual_income: pd.DataFrame) -> pd.DataFrame:
    panel = annual_income.copy().sort_values(["ticker", "fiscal_year"])
    metrics = [
        "revenue",
        "gross_profit",
        "cost_of_revenue",
        "selling_general_and_administrative",
        "net_income",
        "operating_cash_flow",
        "capital_expenditure",
    ]

    rows = []
    for ticker, group in panel.groupby("ticker"):
        group = group.sort_values("fiscal_year").reset_index(drop=True)
        for idx, current in group.iterrows():
            if idx == 0:
                continue
            previous = group.iloc[idx - 1]
            if (
                pd.isna(current["fiscal_year"])
                or pd.isna(previous["fiscal_year"])
                or int(current["fiscal_year"]) - int(previous["fiscal_year"]) != 1
            ):
                continue

            for metric in metrics:
                if metric not in group.columns:
                    continue
                current_value = current.get(metric, np.nan)
                previous_value = previous.get(metric, np.nan)
                growth = (
                    current_value / previous_value - 1
                    if pd.notna(current_value)
                    and pd.notna(previous_value)
                    and previous_value != 0
                    else np.nan
                )
                rows.append(
                    {
                        "ticker": ticker,
                        "fiscal_year": int(current["fiscal_year"]),
                        "metric": metric,
                        "current_value": current_value,
                        "prior_year_value": previous_value,
                        "year_over_year_growth": growth,
                        "status": (
                            "calculated" if pd.notna(growth)
                            else "not_calculated_missing_or_zero_prior_value"
                        ),
                    }
                )

    return pd.DataFrame(rows)


def build_working_capital(
    annual_income: pd.DataFrame,
    annual_balance: pd.DataFrame,
    quarterly_income: pd.DataFrame,
    quarterly_balance: pd.DataFrame,
) -> pd.DataFrame:
    annual = attach_prior_balances(annual_income, annual_balance, "annual")
    quarterly = attach_prior_balances(quarterly_income, quarterly_balance, "quarterly")

    rows = []
    for period_type, panel in [("annual", annual), ("quarterly", quarterly)]:
        for _, row in panel.iterrows():
            period_days = (
                (row["period_end"] - row["period_start"]).days + 1
                if pd.notna(row.get("period_start")) and pd.notna(row.get("period_end"))
                else (365 if period_type == "annual" else 91)
            )
            annualization_days = 365 if period_type == "annual" else 365 / period_days

            revenue = row.get("revenue", np.nan)
            cost = row.get("cost_of_revenue", np.nan)

            avg_receivables = average_pair(
                row.get("accounts_receivable", np.nan),
                row.get("prior_accounts_receivable", np.nan),
            )
            avg_inventory = average_pair(
                row.get("inventory", np.nan),
                row.get("prior_inventory", np.nan),
            )
            avg_payables = average_pair(
                row.get("accounts_payable", np.nan),
                row.get("prior_accounts_payable", np.nan),
            )

            dso = (
                safe_divide(avg_receivables, revenue) * annualization_days
                if pd.notna(avg_receivables) and pd.notna(revenue)
                else np.nan
            )
            dio = (
                safe_divide(avg_inventory, cost) * annualization_days
                if pd.notna(avg_inventory) and pd.notna(cost)
                else np.nan
            )
            dpo = (
                safe_divide(avg_payables, cost) * annualization_days
                if pd.notna(avg_payables) and pd.notna(cost)
                else np.nan
            )
            ccc = dso + dio - dpo if all(pd.notna(x) for x in [dso, dio, dpo]) else np.nan

            current_assets = row.get("current_assets", np.nan)
            current_liabilities = row.get("current_liabilities", np.nan)
            nwc = (
                current_assets - current_liabilities
                if pd.notna(current_assets) and pd.notna(current_liabilities)
                else np.nan
            )

            rows.append(
                {
                    "ticker": row["ticker"],
                    "period_type": period_type,
                    "fiscal_year": row["fiscal_year"],
                    "fiscal_period": row.get("fiscal_period", "FY"),
                    "period_start": row.get("period_start"),
                    "period_end": row["period_end"],
                    "days_in_period": period_days,
                    "average_receivables": avg_receivables,
                    "average_inventory": avg_inventory,
                    "average_payables": avg_payables,
                    "days_sales_outstanding": dso,
                    "days_inventory_outstanding": dio,
                    "days_payables_outstanding": dpo,
                    "cash_conversion_cycle": ccc,
                    "net_working_capital": nwc,
                    "payables_days_method": "cost_of_revenue_proxy_for_purchases",
                    "status": (
                        "calculated"
                        if all(pd.notna(x) for x in [dso, dio, dpo, ccc])
                        else "partial_missing_inputs"
                    ),
                    "notes": (
                        "DPO uses cost of revenue as a proxy for purchases; "
                        "actual purchases are not yet extracted."
                    ),
                }
            )

    return pd.DataFrame(rows)


def average_pair(current, prior):
    if pd.isna(current) or pd.isna(prior):
        return np.nan
    return (current + prior) / 2


def attach_prior_balances(
    income_panel: pd.DataFrame,
    balance_panel: pd.DataFrame,
    period_type: str,
) -> pd.DataFrame:
    if income_panel.empty or balance_panel.empty:
        return pd.DataFrame()

    balances = balance_panel.copy().sort_values(["ticker", "period_end"])
    rows = []

    for _, flow in income_panel.iterrows():
        ticker = flow["ticker"]
        end = flow["period_end"]
        prior_candidates = balances[
            (balances["ticker"] == ticker)
            & (balances["period_end"] < end)
        ].sort_values("period_end")

        current_candidates = balances[
            (balances["ticker"] == ticker)
            & (balances["period_end"] == end)
        ]

        if current_candidates.empty or prior_candidates.empty:
            continue

        current_balance = current_candidates.iloc[-1]
        prior_balance = prior_candidates.iloc[-1]
        day_gap = (end - prior_balance["period_end"]).days
        if period_type == "annual":
            if not 300 <= day_gap <= 430:
                continue
        else:
            if not 70 <= day_gap <= 110:
                continue

        combined = flow.to_dict()
        for metric in [
            "accounts_receivable",
            "inventory",
            "accounts_payable",
            "current_assets",
            "current_liabilities",
        ]:
            combined[metric] = current_balance.get(metric, np.nan)
            combined[f"prior_{metric}"] = prior_balance.get(metric, np.nan)

        combined["period_type"] = period_type
        rows.append(combined)

    return pd.DataFrame(rows)


def build_cash_flow_quality(
    annual_income: pd.DataFrame,
    annual_ratios: pd.DataFrame,
) -> pd.DataFrame:
    panel = annual_income.copy()
    ratio_cols = [
        "fiscal_year", "cfo_to_net_income", "fcf_margin", "capex_to_cfo"
    ]
    available = [c for c in ratio_cols if c in annual_ratios.columns]
    if len(available) > 1:
        panel = panel.merge(
            annual_ratios[available].drop_duplicates("fiscal_year"),
            on="fiscal_year",
            how="left",
        )

    rows = []
    for _, row in panel.iterrows():
        ocf = row.get("operating_cash_flow", np.nan)
        ni = row.get("net_income", np.nan)
        capex = row.get("capital_expenditure", np.nan)
        fcf = ocf - abs(capex) if pd.notna(ocf) and pd.notna(capex) else np.nan

        rows.append(
            {
                "ticker": row["ticker"],
                "fiscal_year": row["fiscal_year"],
                "operating_cash_flow": ocf,
                "net_income": ni,
                "capital_expenditure": capex,
                "free_cash_flow": fcf,
                "cfo_to_net_income": row.get("cfo_to_net_income", safe_divide(ocf, ni)),
                "fcf_margin": row.get(
                    "fcf_margin",
                    safe_divide(fcf, row.get("revenue", np.nan)),
                ),
                "capex_to_cfo": row.get("capex_to_cfo", safe_divide(abs(capex), ocf)),
                "cfo_below_net_income": (
                    ocf < ni if pd.notna(ocf) and pd.notna(ni) else pd.NA
                ),
                "status": "calculated",
                "interpretation_note": (
                    "CFO below net income is a prompt to investigate working capital "
                    "and non-cash adjustments; it is not automatically an earnings-quality failure."
                ),
            }
        )

    return pd.DataFrame(rows)


def build_summary(
    dupont: pd.DataFrame,
    growth: pd.DataFrame,
    working_capital: pd.DataFrame,
    cash_flow: pd.DataFrame,
) -> pd.DataFrame:
    rows = []

    if not dupont.empty:
        latest = dupont.sort_values("fiscal_year").iloc[-1]
        rows.append(
            {
                "analysis": "latest_dupont",
                "fiscal_year": latest["fiscal_year"],
                "metric": "dupont_roe",
                "value": latest["dupont_roe"],
                "unit": "%",
                "note": "DuPont ROE = net margin * asset turnover * equity multiplier.",
            }
        )

    if not growth.empty:
        latest_growth = growth[growth["metric"] == "revenue"].sort_values("fiscal_year")
        if not latest_growth.empty:
            latest = latest_growth.iloc[-1]
            rows.append(
                {
                    "analysis": "latest_growth",
                    "fiscal_year": latest["fiscal_year"],
                    "metric": "revenue_yoy_growth",
                    "value": latest["year_over_year_growth"],
                    "unit": "%",
                    "note": "Annual revenue year-over-year growth.",
                }
            )

    if not working_capital.empty:
        annual_wc = working_capital[
            working_capital["period_type"] == "annual"
        ].sort_values("fiscal_year")
        if not annual_wc.empty:
            latest = annual_wc.iloc[-1]
            for metric in [
                "days_sales_outstanding",
                "days_inventory_outstanding",
                "days_payables_outstanding",
                "cash_conversion_cycle",
            ]:
                rows.append(
                    {
                        "analysis": "latest_working_capital",
                        "fiscal_year": latest["fiscal_year"],
                        "metric": metric,
                        "value": latest[metric],
                        "unit": "days",
                        "note": latest["notes"],
                    }
                )

    if not cash_flow.empty:
        latest = cash_flow.sort_values("fiscal_year").iloc[-1]
        for metric in ["cfo_to_net_income", "fcf_margin", "capex_to_cfo"]:
            rows.append(
                {
                    "analysis": "latest_cash_flow_quality",
                    "fiscal_year": latest["fiscal_year"],
                    "metric": metric,
                    "value": latest[metric],
                    "unit": "ratio_or_percent_decimal",
                    "note": latest["interpretation_note"],
                }
            )

    return pd.DataFrame(rows)


def main():
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    facts, annual_ratios, quarterly_ratios = load_inputs()

    annual_income = make_panel(facts, "income_statement", "annual")
    annual_cash_flow = make_panel(facts, "cash_flow", "annual")
    annual_income = annual_income.merge(
        annual_cash_flow[
            ["ticker", "fiscal_year", "period_end", "operating_cash_flow", "capital_expenditure"]
        ],
        on=["ticker", "fiscal_year", "period_end"],
        how="left",
    )

    annual_balance = make_panel(facts, "balance_sheet", "annual")

    quarterly_income = make_panel(facts, "income_statement", "quarterly")
    quarterly_cash_flow = make_panel(facts, "cash_flow", "quarterly")
    quarterly_income = quarterly_income.merge(
        quarterly_cash_flow[
            ["ticker", "fiscal_year", "period_end", "operating_cash_flow", "capital_expenditure"]
        ],
        on=["ticker", "fiscal_year", "period_end"],
        how="left",
    )

    quarterly_balance = make_panel(facts, "balance_sheet", "quarterly")

    dupont = build_dupont(annual_income, annual_balance)
    growth = build_growth_analysis(annual_income)
    working_capital = build_working_capital(
        annual_income,
        annual_balance,
        quarterly_income,
        quarterly_balance,
    )
    cash_flow_quality = build_cash_flow_quality(annual_income, annual_ratios)
    summary = build_summary(dupont, growth, working_capital, cash_flow_quality)

    outputs = [
        ("DuPont analysis", dupont, OUTPUTS["dupont"]),
        ("Growth analysis", growth, OUTPUTS["growth"]),
        ("Working capital analysis", working_capital, OUTPUTS["working_capital"]),
        ("Cash flow quality analysis", cash_flow_quality, OUTPUTS["cash_flow"]),
        ("Summary", summary, OUTPUTS["summary"]),
    ]

    print("\nNIKE FINANCIAL PERFORMANCE ANALYSIS")
    print("-----------------------------------")
    for label, frame, path in outputs:
        frame.to_csv(path, index=False)
        print(f"{label}: {len(frame):,} rows -> {path}")

    if not dupont.empty:
        print("\nDuPont reconciliation:")
        print(dupont[["fiscal_year", "dupont_roe", "direct_roe", "reconciliation_difference", "status"]].tail(5).to_string(index=False))

    if not working_capital.empty:
        latest = working_capital[
            working_capital["period_type"] == "annual"
        ].sort_values("fiscal_year").tail(1)
        if not latest.empty:
            print("\nLatest annual working-capital metrics:")
            cols = [
                "fiscal_year", "days_sales_outstanding",
                "days_inventory_outstanding", "days_payables_outstanding",
                "cash_conversion_cycle", "net_working_capital",
            ]
            print(latest[cols].to_string(index=False))

    print("\nAnalysis complete.")


if __name__ == "__main__":
    main()
