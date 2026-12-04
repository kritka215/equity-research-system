
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed"

CHANGES_FILE = DATA / "observation_changed_values.csv"
HISTORY_FILE = DATA / "nike_normalized_observation_history.csv"


def main():

    changes = pd.read_csv(CHANGES_FILE)
    history = pd.read_csv(HISTORY_FILE)

    changes["period_end"] = pd.to_datetime(
        changes["period_end"], errors="coerce"
    )

    changes["fiscal_year"] = changes["period_end"].dt.year

    changes["abs_percentage_change"] = (
        changes["percentage_change"].abs()
    )

    # ------------------------------------------------
    # 1. Changes by fiscal year
    # ------------------------------------------------

    print("\nCHANGES BY FISCAL YEAR")
    print("=" * 60)

    yearly = (
        changes.groupby("fiscal_year")
        .agg(
            changed_observations=("metric", "count"),
            distinct_metrics=("metric", "nunique"),
            median_abs_change=("abs_percentage_change", "median"),
            maximum_abs_change=("abs_percentage_change", "max"),
        )
        .reset_index()
    )

    print(yearly.to_string(index=False))

    print("\nWORKING WINDOW: FY2017 ONWARD")

    working = changes[
        changes["fiscal_year"] >= 2017
    ]

    print("Changed observations:", len(working))
    print(
        "Distinct metrics:",
        working["metric"].nunique()
    )

    # ------------------------------------------------
    # 2. Absolute percentage change distribution
    # ------------------------------------------------

    bins = [-0.000001, 0.1, 0.5, 1, 5, 10, float("inf")]

    labels = [
        "<=0.1%",
        "0.1–0.5%",
        "0.5–1%",
        "1–5%",
        "5–10%",
        ">10%",
    ]

    changes["change_size_bucket"] = pd.cut(
        changes["abs_percentage_change"],
        bins=bins,
        labels=labels,
        include_lowest=True,
    )

    print("\nABSOLUTE PERCENTAGE CHANGE DISTRIBUTION")
    print("=" * 60)

    size_summary = (
        changes.groupby(
            "change_size_bucket",
            observed=False,
        )
        .size()
        .reset_index(name="observations")
    )

    print(size_summary.to_string(index=False))

    print("\nWORKING WINDOW: FY2017 ONWARD")

    working_size = (
        working.assign(
            change_size_bucket=pd.cut(
                working["abs_percentage_change"],
                bins=bins,
                labels=labels,
                include_lowest=True,
            )
        )
        .groupby(
            "change_size_bucket",
            observed=False,
        )
        .size()
        .reset_index(name="observations")
    )

    print(working_size.to_string(index=False))

    # ------------------------------------------------
    # 3. Normalized history schema
    # ------------------------------------------------

    print("\nNORMALIZED HISTORY COLUMNS")
    print("=" * 60)

    for column in history.columns:
        print(column)

    print("\nTotal columns:", len(history.columns))

    # ------------------------------------------------
    # 4. Save diagnostics
    # ------------------------------------------------

    yearly.to_csv(
        DATA / "vintage_changes_by_fiscal_year.csv",
        index=False,
    )

    size_summary.to_csv(
        DATA / "vintage_changes_by_size.csv",
        index=False,
    )

    print("\nDiagnostic files exported.")


if __name__ == "__main__":
    main()
