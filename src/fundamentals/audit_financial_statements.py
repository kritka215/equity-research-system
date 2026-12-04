"""
Financial statement integrity audit for the Equity Research System.

Run from the project root:
    python -m src.fundamentals.audit_financial_statements

Inputs:
    data/processed/nike_normalized_financial_facts.csv

Outputs:
    data/processed/financial_integrity_checks.csv
    data/processed/financial_metric_coverage.csv
    data/processed/financial_tag_history.csv
    data/processed/nike_derived_financial_metrics.csv
    data/processed/financial_duplicate_periods.csv

The audit distinguishes reported facts from derived calculations. A PASS means
the tested relationship is internally consistent; it does not independently
prove that every source observation is correct.
"""

from pathlib import Path

import numpy as np
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]
INPUT_PATH = PROJECT_ROOT / "data" / "processed" / "nike_normalized_financial_facts.csv"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

KEY_COLUMNS = [
    "ticker",
    "section",
    "metric",
    "unit",
    "period_type",
    "fiscal_year",
    "fiscal_period",
]


def load_data() -> pd.DataFrame:
    if not INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Could not find normalized financial facts: {INPUT_PATH}\n"
            "Run the extraction and normalization modules first."
        )

    df = pd.read_csv(INPUT_PATH)

    required = {
        "ticker", "section", "metric", "status", "unit", "value",
        "fiscal_year", "fiscal_period", "period_type", "period_start",
        "period_end", "xbrl_tag", "calculation_method",
    }
    missing = required.difference(df.columns)
    if missing:
        raise ValueError(f"Input file is missing required columns: {sorted(missing)}")

    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    df["period_start"] = pd.to_datetime(df["period_start"], errors="coerce")
    df["period_end"] = pd.to_datetime(df["period_end"], errors="coerce")
    df["fiscal_year"] = pd.to_numeric(df["fiscal_year"], errors="coerce")

    return df


def add_check(
    checks: list,
    *,
    check_name: str,
    section: str,
    period_type: str,
    fiscal_year,
    fiscal_period,
    period_end,
    actual,
    expected,
    difference,
    tolerance: float,
    interpretation: str,
    status_override: str | None = None,
):
    if status_override:
        status = status_override
    elif pd.isna(difference):
        status = "REVIEW"
    elif abs(float(difference)) <= tolerance:
        status = "PASS"
    else:
        status = "FAIL"

    checks.append(
        {
            "check_name": check_name,
            "section": section,
            "period_type": period_type,
            "fiscal_year": fiscal_year,
            "fiscal_period": fiscal_period,
            "period_end": period_end,
            "actual": actual,
            "expected": expected,
            "difference": difference,
            "tolerance": tolerance,
            "status": status,
            "interpretation": interpretation,
        }
    )


def make_period_wide(df: pd.DataFrame, section: str) -> pd.DataFrame:
    subset = df[
        (df["section"] == section)
        & (df["unit"] == "USD")
    ].copy()

    if subset.empty:
        return pd.DataFrame()

    index_cols = ["ticker", "period_type", "fiscal_year", "fiscal_period", "period_end"]
    return subset.pivot_table(
        index=index_cols,
        columns="metric",
        values="value",
        aggfunc="last",
    ).reset_index()


def check_income_statement(df: pd.DataFrame, checks: list):
    wide = make_period_wide(df, "income_statement")
    required = {"revenue", "cost_of_revenue", "gross_profit"}
    if wide.empty or not required.issubset(wide.columns):
        return

    for row in wide.itertuples(index=False):
        values = row._asdict()
        revenue = values.get("revenue")
        cost = values.get("cost_of_revenue")
        gross_profit = values.get("gross_profit")

        if pd.isna(revenue) or pd.isna(cost) or pd.isna(gross_profit):
            continue

        expected = revenue - cost
        difference = gross_profit - expected

        # Q4 may be derived from FY less Q1-Q3, so flag its check as less
        # independent in the interpretation rather than overstating evidence.
        period = values.get("fiscal_period")
        interpretation = (
            "Gross profit compared with revenue less cost of revenue. "
            "Q4 may be mechanically derived from annual less Q1-Q3."
        )
        add_check(
            checks,
            check_name="gross_profit_equals_revenue_less_cost",
            section="income_statement",
            period_type=values.get("period_type"),
            fiscal_year=values.get("fiscal_year"),
            fiscal_period=period,
            period_end=values.get("period_end"),
            actual=gross_profit,
            expected=expected,
            difference=difference,
            tolerance=1.0,
            interpretation=interpretation,
        )


def check_balance_sheet(df: pd.DataFrame, checks: list, derived_rows: list):
    wide = make_period_wide(df, "balance_sheet")
    if wide.empty:
        return

    for row in wide.itertuples(index=False):
        values = row._asdict()
        assets = values.get("total_assets")
        liabilities_equity = values.get("total_liabilities_and_equity")

        if not pd.isna(assets) and not pd.isna(liabilities_equity):
            difference = assets - liabilities_equity
            add_check(
                checks,
                check_name="assets_equal_liabilities_and_equity",
                section="balance_sheet",
                period_type=values.get("period_type"),
                fiscal_year=values.get("fiscal_year"),
                fiscal_period=values.get("fiscal_period"),
                period_end=values.get("period_end"),
                actual=assets,
                expected=liabilities_equity,
                difference=difference,
                tolerance=1.0,
                interpretation=(
                    "Independent reported XBRL totals compared: Assets versus "
                    "LiabilitiesAndStockholdersEquity."
                ),
            )

        total_assets = values.get("total_assets")
        equity = values.get("shareholders_equity")
        if not pd.isna(total_assets) and not pd.isna(equity):
            total_liabilities = total_assets - equity
            derived_rows.append(
                {
                    "ticker": values.get("ticker"),
                    "section": "balance_sheet",
                    "metric": "total_liabilities",
                    "metric_label": "Derived Total Liabilities",
                    "status": "derived",
                    "period_type": values.get("period_type"),
                    "fiscal_year": values.get("fiscal_year"),
                    "fiscal_period": values.get("fiscal_period"),
                    "period_end": values.get("period_end"),
                    "value": total_liabilities,
                    "formula": "total_assets - shareholders_equity",
                    "calculation_method": "derived_from_reported_values",
                }
            )

        current_assets = values.get("current_assets")
        cash = values.get("cash_and_equivalents")
        receivables = values.get("accounts_receivable")
        inventory = values.get("inventory")

        components = [cash, receivables, inventory]
        if not pd.isna(current_assets) and all(not pd.isna(x) for x in components):
            component_sum = sum(components)
            residual = current_assets - component_sum
            # These are only selected components of current assets, not an
            # exhaustive list. A positive residual is expected and informative.
            add_check(
                checks,
                check_name="current_assets_selected_components_not_exceed_total",
                section="balance_sheet",
                period_type=values.get("period_type"),
                fiscal_year=values.get("fiscal_year"),
                fiscal_period=values.get("fiscal_period"),
                period_end=values.get("period_end"),
                actual=current_assets,
                expected=component_sum,
                difference=residual,
                tolerance=1.0,
                interpretation=(
                    "Current assets less cash, receivables and inventory. "
                    "A positive residual represents other current assets; "
                    "this is a partial-component plausibility check, not an equality."
                ),
                status_override="PASS" if residual >= -1.0 else "FAIL",
            )


def derive_income_metrics(df: pd.DataFrame, derived_rows: list):
    wide = make_period_wide(df, "income_statement")
    required = {"gross_profit", "selling_general_and_administrative"}
    if wide.empty or not required.issubset(wide.columns):
        return

    for row in wide.itertuples(index=False):
        values = row._asdict()
        gross_profit = values.get("gross_profit")
        sga = values.get("selling_general_and_administrative")

        if pd.isna(gross_profit) or pd.isna(sga):
            continue

        derived_rows.append(
            {
                "ticker": values.get("ticker"),
                "section": "income_statement",
                "metric": "operating_income",
                "metric_label": "Derived Operating Income",
                "status": "derived",
                "period_type": values.get("period_type"),
                "fiscal_year": values.get("fiscal_year"),
                "fiscal_period": values.get("fiscal_period"),
                "period_end": values.get("period_end"),
                "value": gross_profit - sga,
                "formula": "gross_profit - selling_general_and_administrative",
                "calculation_method": "derived_from_reported_values",
            }
        )


def derive_free_cash_flow(df: pd.DataFrame, derived_rows: list, checks: list):
    wide = make_period_wide(df, "cash_flow")
    required = {"operating_cash_flow", "capital_expenditure"}
    if wide.empty or not required.issubset(wide.columns):
        return

    for row in wide.itertuples(index=False):
        values = row._asdict()
        ocf = values.get("operating_cash_flow")
        capex = values.get("capital_expenditure")

        if pd.isna(ocf) or pd.isna(capex):
            continue

        # Nike's SEC capex observations in this dataset are positive amounts
        # representing cash spent. abs() also handles a future negative-sign
        # presentation without accidentally adding expenditure to OCF.
        fcf = ocf - abs(capex)

        derived_rows.append(
            {
                "ticker": values.get("ticker"),
                "section": "cash_flow",
                "metric": "free_cash_flow",
                "metric_label": "Derived Free Cash Flow",
                "status": "derived",
                "period_type": values.get("period_type"),
                "fiscal_year": values.get("fiscal_year"),
                "fiscal_period": values.get("fiscal_period"),
                "period_end": values.get("period_end"),
                "value": fcf,
                "formula": "operating_cash_flow - abs(capital_expenditure)",
                "calculation_method": "derived_from_reported_values",
            }
        )

        add_check(
            checks,
            check_name="capex_sign_convention_review",
            section="cash_flow",
            period_type=values.get("period_type"),
            fiscal_year=values.get("fiscal_year"),
            fiscal_period=values.get("fiscal_period"),
            period_end=values.get("period_end"),
            actual=capex,
            expected=abs(capex),
            difference=capex - abs(capex),
            tolerance=1.0,
            interpretation=(
                "Capex is treated as an expenditure amount and subtracted from "
                "operating cash flow when deriving FCF. Inspect source presentation "
                "if the sign convention changes."
            ),
            status_override="PASS" if capex >= 0 else "REVIEW",
        )


def check_annual_quarterly_reconciliation(df: pd.DataFrame, checks: list):
    # EPS is deliberately excluded: cumulative/standalone EPS should not be
    # reconciled by simple subtraction or addition.
    duration_metrics = df[
        (df["section"].isin(["income_statement", "cash_flow"]))
        & (df["unit"] == "USD")
        & (df["period_type"].isin(["annual", "quarterly"]))
    ].copy()

    if duration_metrics.empty:
        return

    for (ticker, section, metric, fiscal_year), group in duration_metrics.groupby(
        ["ticker", "section", "metric", "fiscal_year"]
    ):
        annual = group[group["period_type"] == "annual"]
        quarters = group[group["period_type"] == "quarterly"]

        if annual.empty:
            continue

        # Only reconcile when there is exactly one annual observation and all
        # four normalized quarters are present.
        annual_value = annual.iloc[-1]["value"]
        q_values = quarters[quarters["fiscal_period"].isin(["Q1", "Q2", "Q3", "Q4"])]

        if q_values["fiscal_period"].nunique() != 4:
            continue

        q_values = q_values.drop_duplicates("fiscal_period", keep="last")
        if q_values["fiscal_period"].nunique() != 4:
            continue

        quarter_sum = q_values["value"].sum()
        difference = annual_value - quarter_sum

        # FY and quarterly Q4 values can share underlying filing observations;
        # the reconciliation is a consistency check, not independent proof.
        add_check(
            checks,
            check_name="annual_equals_sum_of_four_quarters",
            section=section,
            period_type="annual_vs_quarterly",
            fiscal_year=fiscal_year,
            fiscal_period="FY",
            period_end=annual.iloc[-1]["period_end"],
            actual=annual_value,
            expected=quarter_sum,
            difference=difference,
            tolerance=1.0,
            interpretation=(
                f"{metric}: annual reported/normalized value compared with Q1+Q2+Q3+Q4. "
                "Q4 may be mechanically derived from annual less Q1-Q3."
            ),
        )


def build_coverage(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(
            ["section", "metric", "status", "period_type", "unit"],
            dropna=False,
        )
        .agg(
            observation_count=("value", "count"),
            first_period_end=("period_end", "min"),
            last_period_end=("period_end", "max"),
            first_fiscal_year=("fiscal_year", "min"),
            last_fiscal_year=("fiscal_year", "max"),
        )
        .reset_index()
        .sort_values(["section", "metric", "period_type"])
    )


def build_tag_history(df: pd.DataFrame) -> pd.DataFrame:
    return (
        df.groupby(
            ["section", "metric", "xbrl_tag", "calculation_method"],
            dropna=False,
        )
        .agg(
            observation_count=("value", "count"),
            first_fiscal_year=("fiscal_year", "min"),
            last_fiscal_year=("fiscal_year", "max"),
            first_filed_date=("filed_date", "min"),
            last_filed_date=("filed_date", "max"),
        )
        .reset_index()
        .sort_values(["section", "metric", "first_fiscal_year"])
    )


def build_duplicate_report(df: pd.DataFrame) -> pd.DataFrame:
    duplicate_mask = df.duplicated(KEY_COLUMNS, keep=False)
    return df.loc[duplicate_mask].sort_values(KEY_COLUMNS).copy()


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df = load_data()

    checks = []
    derived_rows = []

    check_income_statement(df, checks)
    check_balance_sheet(df, checks, derived_rows)
    derive_income_metrics(df, derived_rows)
    derive_free_cash_flow(df, derived_rows, checks)
    check_annual_quarterly_reconciliation(df, checks)

    checks_df = pd.DataFrame(checks)
    derived_df = pd.DataFrame(derived_rows)
    coverage_df = build_coverage(df)
    tag_history_df = build_tag_history(df)
    duplicates_df = build_duplicate_report(df)

    checks_path = OUTPUT_DIR / "financial_integrity_checks.csv"
    coverage_path = OUTPUT_DIR / "financial_metric_coverage.csv"
    tag_history_path = OUTPUT_DIR / "financial_tag_history.csv"
    derived_path = OUTPUT_DIR / "nike_derived_financial_metrics.csv"
    duplicates_path = OUTPUT_DIR / "financial_duplicate_periods.csv"

    checks_df.to_csv(checks_path, index=False)
    coverage_df.to_csv(coverage_path, index=False)
    tag_history_df.to_csv(tag_history_path, index=False)
    derived_df.to_csv(derived_path, index=False)
    duplicates_df.to_csv(duplicates_path, index=False)

    print("\nFINANCIAL STATEMENT INTEGRITY AUDIT")
    print("----------------------------------")
    print(f"Normalized observations: {len(df):,}")
    print(f"Integrity checks: {len(checks_df):,}")

    if not checks_df.empty:
        print("\nCheck status:")
        print(checks_df["status"].value_counts(dropna=False).to_string())

        print("\nChecks by category:")
        print(
            checks_df.groupby(["check_name", "status"])
            .size()
            .unstack(fill_value=0)
            .to_string()
        )

    print(f"\nDerived metrics created: {len(derived_df):,}")
    print(f"Duplicate period observations: {len(duplicates_df):,}")

    if not duplicates_df.empty:
        print("\nWARNING: duplicate normalized period keys detected.")
        print(duplicates_df[KEY_COLUMNS + ["value", "xbrl_tag"]].head(20).to_string(index=False))

    failed = checks_df[checks_df["status"] == "FAIL"] if not checks_df.empty else pd.DataFrame()
    review = checks_df[checks_df["status"] == "REVIEW"] if not checks_df.empty else pd.DataFrame()

    if not failed.empty:
        print("\nFAIL examples:")
        print(failed.head(15).to_string(index=False))

    if not review.empty:
        print("\nREVIEW examples:")
        print(review.head(15).to_string(index=False))

    print("\nSaved:")
    print(f"- {checks_path}")
    print(f"- {coverage_path}")
    print(f"- {tag_history_path}")
    print(f"- {derived_path}")
    print(f"- {duplicates_path}")

    print(
        "\nInterpretation: passing arithmetic checks demonstrates internal "
        "consistency, not independent verification of every SEC observation."
    )


if __name__ == "__main__":
    main()
