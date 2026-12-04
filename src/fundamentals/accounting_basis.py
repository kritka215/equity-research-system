
from pathlib import Path

import pandas as pd
import yaml


ROOT = Path(__file__).resolve().parents[2]

RAW_FILE = ROOT / "data" / "processed" / "nike_all_financial_facts.csv"
CONFIG_FILE = ROOT / "config" / "accounting_basis_overrides.yaml"
OUTPUT_FILE = ROOT / "data" / "processed" / "accounting_basis_validation.csv"


def load_config():
    with open(CONFIG_FILE, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}

    events = config.get("events", [])
    lookup = {}

    for event in events:
        ticker = event["ticker"]
        metric = event["metric"]
        fiscal_year = int(event["fiscal_year"])
        event_id = event["event_id"]
        standard = event["accounting_standard"]

        for override in event.get("basis_overrides", []):
            accession = str(override["accession_number"])

            period_start = pd.Timestamp(
                override["period_start"]
            ).date()

            period_end = pd.Timestamp(
                override["period_end"]
            ).date()

            key = (
                ticker,
                metric,
                accession,
                period_start,
                period_end,
            )

            if key in lookup:
                raise ValueError(
                    f"Duplicate accounting-basis override: {key}"
                )

            lookup[key] = {
                "basis_id": override["basis_id"],
                "basis_event_id": event_id,
                "accounting_standard": standard,
                "basis_description": override.get(
                    "description", ""
                ),
                "event_fiscal_year": fiscal_year,
            }

    return lookup


def annotate_source_observations(data, lookup):
    data = data.copy()

    defaults = {
        "basis_id": "reported",
        "basis_event_id": "",
        "accounting_standard": "",
        "basis_description": "",
    }

    for column, default in defaults.items():
        data[column] = default

    for index, row in data.iterrows():
        if pd.isna(row.get("period_start")):
            continue

        if pd.isna(row.get("period_end")):
            continue

        key = (
            row["ticker"],
            row["metric"],
            str(row["accession_number"]),
            pd.Timestamp(row["period_start"]).date(),
            pd.Timestamp(row["period_end"]).date(),
        )

        match = lookup.get(key)

        if match is None:
            continue

        for column in defaults:
            data.at[index, column] = match[column]

    return data


def assess_source_basis(source_rows):
    if source_rows.empty:
        return "unverified"

    basis_ids = set(source_rows["basis_id"].dropna())

    if not basis_ids:
        return "unverified"

    if len(basis_ids) > 1:
        return "unverified"

    basis_id = next(iter(basis_ids))

    if basis_id.startswith("recast_"):
        return "recast_adjusted"

    if basis_id == "reported":
        return "consistent_no_known_override"

    return "consistent"


def calculate_available_date(source_rows):
    if source_rows.empty:
        return None

    dates = pd.to_datetime(
        source_rows["filed_date"], errors="coerce"
    ).dropna()

    if dates.empty:
        return None

    return dates.max().date()


def validate_fy2017_cashflow():
    data = pd.read_csv(RAW_FILE)

    data["period_start"] = pd.to_datetime(
        data["period_start"], errors="coerce"
    )

    data["period_end"] = pd.to_datetime(
        data["period_end"], errors="coerce"
    )

    data["filed_date"] = pd.to_datetime(
        data["filed_date"], errors="coerce"
    )

    lookup = load_config()

    annotated = annotate_source_observations(data, lookup)

    # Select only FY2017 economic periods.
    # Nike's FY2017 began June 1, 2016 and ended May 31, 2017.
    selected = annotated[
        (annotated["ticker"] == "NKE")
        & (annotated["metric"] == "operating_cash_flow")
        & (annotated["period_start"] == pd.Timestamp("2016-06-01"))
    ].copy()

    selected = selected.sort_values(
        ["period_end", "filed_date", "accession_number"]
    )

    selected["period_start"] = (
        selected["period_start"].dt.strftime("%Y-%m-%d")
    )

    selected["period_end"] = (
        selected["period_end"].dt.strftime("%Y-%m-%d")
    )

    selected["filed_date"] = (
        selected["filed_date"].dt.strftime("%Y-%m-%d")
    )

    columns = [
        "period_start",
        "period_end",
        "value",
        "filed_date",
        "accession_number",
        "basis_id",
        "basis_event_id",
        "accounting_standard",
        "basis_description",
    ]

    selected[columns].to_csv(OUTPUT_FILE, index=False)

    print("\nACCOUNTING BASIS VALIDATION")
    print("=" * 65)
    print(f"Source observations: {len(selected)}")
    print(f"Configured overrides: {len(lookup)}")
    print(f"Saved: {OUTPUT_FILE}")

    print("\nBasis classification:")
    print(selected[columns].to_string(index=False))

    print("\nBasis counts:")
    print(selected["basis_id"].value_counts().to_string())

    print("\nPeriod-level basis assessment:")

    for period_end, group in selected.groupby("period_end"):
        assessment = assess_source_basis(group)
        available_date = calculate_available_date(group)

        print(
            f"{period_end}: {assessment}; "
            f"latest source filing: {available_date}"
        )


if __name__ == "__main__":
    validate_fy2017_cashflow()
