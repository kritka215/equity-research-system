
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

RAW_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_all_financial_facts.csv"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_normalized_observation_history.csv"
)

REQUIRED_COLUMNS = [
    "ticker",
    "section",
    "metric",
    "metric_label",
    "unit",
    "value",
    "period_start",
    "period_end",
    "fiscal_year",
    "fiscal_period",
    "form",
    "filed_date",
    "accession_number",
    "xbrl_tag",
]


def load_raw_observations(path: Path) -> pd.DataFrame:
    """Load the extracted SEC observations."""

    if not path.exists():
        raise FileNotFoundError(
            f"Raw observations file not found: {path}"
        )

    data = pd.read_csv(path)

    missing = [
        column
        for column in REQUIRED_COLUMNS
        if column not in data.columns
    ]

    if missing:
        raise ValueError(
            f"Raw data is missing required columns: {missing}"
        )

    return data


def add_availability_metadata(data: pd.DataFrame) -> pd.DataFrame:
    """
    Add point-in-time availability metadata.

    For directly reported SEC observations, filed_date is used
    as the initial available_date.

    Exact publication timestamps and earnings-release dates
    will be incorporated in a later stage.
    """

    data = data.copy()

    data["filed_date"] = pd.to_datetime(
        data["filed_date"],
        errors="coerce",
    )

    data["available_date"] = data["filed_date"]

    data["is_derived"] = False
    data["calculation_method"] = "direct_sec_observation"

    data["source_accessions"] = data[
        "accession_number"
    ].fillna("").astype(str)

    data["observation_id"] = (
        data["ticker"].fillna("").astype(str)
        + "|"
        + data["metric"].fillna("").astype(str)
        + "|"
        + data["unit"].fillna("").astype(str)
        + "|"
        + data["period_start"].fillna("").astype(str)
        + "|"
        + data["period_end"].fillna("").astype(str)
        + "|"
        + data["accession_number"].fillna("").astype(str)
        + "|"
        + data["xbrl_tag"].fillna("").astype(str)
    )

    return data


def validate_observation_history(data: pd.DataFrame) -> None:
    """Run basic structural and point-in-time integrity checks."""

    if data["observation_id"].duplicated().any():
        duplicates = data.loc[
            data["observation_id"].duplicated(keep=False),
            "observation_id",
        ]

        raise ValueError(
            "Duplicate observation IDs detected:\n"
            + duplicates.to_string(index=False)
        )

    missing_available_dates = data["available_date"].isna().sum()

    if missing_available_dates:
        raise ValueError(
            f"{missing_available_dates} observations have no "
            "available_date. Resolve missing filing dates before "
            "using this dataset for point-in-time analysis."
        )

    invalid_dates = (
        data["available_date"] < data["filed_date"]
    ).sum()

    if invalid_dates:
        raise ValueError(
            f"{invalid_dates} observations have an available_date "
            "earlier than their filed_date."
        )

    if data["value"].isna().any():
        print(
            "WARNING: Some observations have missing values."
        )


def save_observation_history(
    data: pd.DataFrame,
    output_path: Path,
) -> None:
    """Save the complete filing-level observation history."""

    output_path.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    data.to_csv(
        output_path,
        index=False,
        date_format="%Y-%m-%d",
    )


def main():
    print("Loading raw SEC observations...")

    data = load_raw_observations(RAW_FILE)

    print(f"Loaded observations: {len(data):,}")

    print("Adding point-in-time metadata...")

    history = add_availability_metadata(data)

    print("Validating observation history...")

    validate_observation_history(history)

    print("Saving observation history...")

    save_observation_history(
        history,
        OUTPUT_FILE,
    )

    print("\nOBSERVATION HISTORY BUILD COMPLETE")
    print("-----------------------------------")
    print(f"Total observations: {len(history):,}")
    print(
        "Unique observation IDs:",
        history["observation_id"].nunique(),
    )
    print(
        "Available date range:",
        history["available_date"].min().date(),
        "to",
        history["available_date"].max().date(),
    )
    print(f"Output: {OUTPUT_FILE}")


if __name__ == "__main__":
    main()
