
from pathlib import Path
import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"

INPUT_PATH = (
    DATA_DIR / "nike_normalized_observation_history.csv"
)

OUTPUT_PATH = (
    DATA_DIR / "observation_change_diagnostics.csv"
)

SUMMARY_PATH = (
    DATA_DIR / "observation_change_diagnostic_summary.csv"
)

PERIOD_KEYS = [
    "ticker",
    "metric",
    "unit",
    "period_start",
    "period_end",
    "fiscal_period",
    "period_type",
]


def load_history():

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

    data["value"] = pd.to_numeric(
        data["value"],
        errors="coerce",
    )

    return data


def safe_value(row, column):

    value = row.get(column)

    if pd.isna(value):
        return ""

    return str(value)


def classify_change(first, latest):

    first_tag = safe_value(first, "xbrl_tag")
    latest_tag = safe_value(latest, "xbrl_tag")

    first_method = safe_value(
        first,
        "calculation_method",
    )

    latest_method = safe_value(
        latest,
        "calculation_method",
    )

    first_sources = safe_value(
        first,
        "calculation_source_xbrl_tags",
    )

    latest_sources = safe_value(
        latest,
        "calculation_source_xbrl_tags",
    )

    if first_method != latest_method:
        return "calculation_method_changed"

    if first_tag != latest_tag:
        return "primary_xbrl_tag_changed"

    if first_sources != latest_sources:
        return "source_xbrl_tags_changed"

    return "same_tag_value_changed"


def build_diagnostics(data):

    records = []

    data = data.dropna(
        subset=[
            "available_date",
            "value",
        ]
    )

    for key, group in data.groupby(
        PERIOD_KEYS,
        dropna=False,
        sort=False,
    ):

        group = group.sort_values(
            [
                "available_date",
                "accession_number",
            ]
        )

        if len(group) < 2:
            continue

        first = group.iloc[0]
        latest = group.iloc[-1]

        first_value = float(first["value"])
        latest_value = float(latest["value"])

        tolerance = max(
            1e-9,
            abs(first_value) * 1e-10,
        )

        if abs(latest_value - first_value) <= tolerance:
            continue

        absolute_change = latest_value - first_value

        percentage_change = (
            absolute_change / abs(first_value) * 100
            if first_value != 0
            else None
        )

        record = dict(
            zip(
                PERIOD_KEYS,
                key if isinstance(key, tuple) else (key,),
            )
        )

        record.update({
            "first_value": first_value,
            "latest_value": latest_value,
            "absolute_change": absolute_change,
            "percentage_change": percentage_change,

            "first_available_date": first["available_date"],
            "latest_available_date": latest["available_date"],

            "first_accession": first["accession_number"],
            "latest_accession": latest["accession_number"],

            "first_xbrl_tag": safe_value(first, "xbrl_tag"),
            "latest_xbrl_tag": safe_value(latest, "xbrl_tag"),

            "first_source_tags": safe_value(
                first,
                "calculation_source_xbrl_tags",
            ),
            "latest_source_tags": safe_value(
                latest,
                "calculation_source_xbrl_tags",
            ),

            "first_method": safe_value(
                first,
                "calculation_method",
            ),
            "latest_method": safe_value(
                latest,
                "calculation_method",
            ),

            "first_form": safe_value(first, "form"),
            "latest_form": safe_value(latest, "form"),

            "first_filing_fiscal_year": safe_value(
                first,
                "filing_fiscal_year",
            ),
            "latest_filing_fiscal_year": safe_value(
                latest,
                "filing_fiscal_year",
            ),

            "vintage_count": len(group),

            "candidate_classification": classify_change(
                first,
                latest,
            ),

            "review_status": "UNREVIEWED",
        })

        records.append(record)

    return pd.DataFrame(records)


def main():

    print("=" * 70)
    print("OBSERVATION CHANGE INVESTIGATION")
    print("=" * 70)

    data = load_history()

    diagnostics = build_diagnostics(data)

    if diagnostics.empty:
        print("No changed values found.")
        return

    diagnostics = diagnostics.sort_values(
        "absolute_change",
        key=lambda values: values.abs(),
        ascending=False,
    )

    summary = (
        diagnostics.groupby(
            "candidate_classification"
        )
        .agg(
            changed_metric_periods=("metric", "count"),
            distinct_metrics=("metric", "nunique"),
        )
        .reset_index()
    )

    diagnostics.to_csv(
        OUTPUT_PATH,
        index=False,
    )

    summary.to_csv(
        SUMMARY_PATH,
        index=False,
    )

    print("\nClassification summary:")
    print(summary.to_string(index=False))

    print("\nLargest absolute changes:")
    print(
        diagnostics[
            [
                "metric",
                "period_end",
                "first_value",
                "latest_value",
                "percentage_change",
                "candidate_classification",
            ]
        ].head(20).to_string(index=False)
    )

    print("\nFiles saved:")
    print(OUTPUT_PATH.name)
    print(SUMMARY_PATH.name)

    print("\nThese are candidate classifications, not confirmed")
    print("accounting explanations. Filing-level review is required.")


if __name__ == "__main__":
    main()
