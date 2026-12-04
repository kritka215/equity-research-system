
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_normalized_observation_history.csv"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "selected_vintage_investigation.csv"
)


def main():

    data = pd.read_csv(INPUT_PATH)

    for column in [
        "period_start",
        "period_end",
        "filed_date",
        "available_date",
    ]:
        data[column] = pd.to_datetime(
            data[column],
            errors="coerce",
        )

    # Selected cases:
    # - FY2011 revenue
    # - FY2011 cost of revenue
    # - FY2011 SG&A
    # - FY2012 revenue
    # - FY2016 operating cash flow

    cases = [
        ("revenue", "2011-05-31"),
        ("cost_of_revenue", "2011-05-31"),
        ("selling_general_and_administrative", "2011-05-31"),
        ("revenue", "2012-05-31"),
        ("operating_cash_flow", "2016-05-31"),
    ]

    selected = []

    for metric, period_end in cases:

        subset = data[
            (data["metric"] == metric)
            & (
                data["period_end"]
                == pd.Timestamp(period_end)
            )
        ].copy()

        if subset.empty:
            continue

        subset["investigation_case"] = (
            metric + "_" + period_end
        )

        selected.append(subset)

    if not selected:
        print("No matching observations found.")
        return

    result = pd.concat(
        selected,
        ignore_index=True,
    )

    display_columns = [
        "investigation_case",
        "fiscal_year",
        "fiscal_period",
        "period_type",
        "value",
        "filed_date",
        "available_date",
        "form",
        "is_derived",
        "calculation_method",
        "accession_number",
        "xbrl_tag",
        "calculation_source_accession_numbers",
        "calculation_source_xbrl_tags",
    ]

    display_columns = [
        column
        for column in display_columns
        if column in result.columns
    ]

    result = result.sort_values(
        [
            "investigation_case",
            "available_date",
            "accession_number",
        ]
    )

    result[display_columns].to_csv(
        OUTPUT_PATH,
        index=False,
    )

    print("=" * 70)
    print("SELECTED VINTAGE INVESTIGATION")
    print("=" * 70)

    for case_name, group in result.groupby(
        "investigation_case",
        sort=False,
    ):

        print(f"\n{case_name}")
        print("-" * 70)

        print(
            group[display_columns]
            .drop(columns=["investigation_case"])
            .to_string(index=False)
        )

    print("\nSaved:", OUTPUT_PATH.name)


if __name__ == "__main__":
    main()
