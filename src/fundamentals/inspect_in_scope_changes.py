
from pathlib import Path
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed"

CHANGES_FILE = DATA / "observation_changed_values.csv"
DIAGNOSTICS_FILE = DATA / "observation_change_diagnostics.csv"
HISTORY_FILE = DATA / "nike_normalized_observation_history.csv"


def main():

    changes = pd.read_csv(CHANGES_FILE)
    diagnostics = pd.read_csv(DIAGNOSTICS_FILE)
    history = pd.read_csv(HISTORY_FILE)

    for df in [changes, diagnostics, history]:
        df["period_end"] = pd.to_datetime(
            df["period_end"],
            errors="coerce",
        )

    # Use diagnostics for candidate classifications.
    classification_columns = [
        "ticker",
        "metric",
        "period_end",
        "candidate_classification",
    ]

    classifications = diagnostics[
        [
            column for column in classification_columns
            if column in diagnostics.columns
        ]
    ].drop_duplicates()

    # Merge classifications into the changed observations.
    changes = changes.merge(
        classifications,
        on=["ticker", "metric", "period_end"],
        how="left",
    )

    # Nike's fiscal year ends in May.
    # For these annual periods, period-end year is the FY.
    changes["fiscal_year"] = changes["period_end"].dt.year

    in_scope = changes[
        changes["fiscal_year"] >= 2017
    ].copy()

    print("\nIN-SCOPE CHANGES")
    print("=" * 70)

    if in_scope.empty:
        print("No changed observations in FY2017 onward.")
        return

    display_columns = [
        "metric",
        "period_end",
        "first_value",
        "latest_value",
        "percentage_change",
        "candidate_classification",
        "first_accession",
        "latest_accession",
    ]

    print(
        in_scope[display_columns].to_string(index=False)
    )

    # Inspect every vintage for each changed metric-period.
    print("\nFULL FILING HISTORY FOR THESE OBSERVATIONS")
    print("=" * 70)

    history["available_date"] = pd.to_datetime(
        history["available_date"],
        errors="coerce",
    )

    for _, change in in_scope.iterrows():

        subset = history[
            (history["ticker"] == change["ticker"])
            & (history["metric"] == change["metric"])
            & (history["period_end"] == change["period_end"])
        ].copy()

        print(
            f"\n{change['metric']} | "
            f"{change['period_end'].date()}"
        )

        columns = [
            "fiscal_period",
            "period_type",
            "value",
            "available_date",
            "accession_number",
            "xbrl_tag",
            "calculation_method",
            "calculation_source_accession_numbers",
        ]

        print(
            subset[columns]
            .sort_values("available_date")
            .to_string(index=False)
        )

    in_scope.to_csv(
        DATA / "in_scope_vintage_changes.csv",
        index=False,
    )

    print("\nSaved: in_scope_vintage_changes.csv")


if __name__ == "__main__":
    main()
