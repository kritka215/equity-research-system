
from pathlib import Path
import hashlib
import sys

import pandas as pd
import yaml


# ============================================================
# PATHS AND CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

FUNDAMENTALS_DIR = PROJECT_ROOT / "src" / "fundamentals"

CONFIG_PATH = PROJECT_ROOT / "config" / "financial_tags.yaml"

RAW_INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_all_financial_facts.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"

RAW_HISTORY_OUTPUT = (
    OUTPUT_DIR / "nike_raw_observation_history.csv"
)

NORMALIZED_HISTORY_OUTPUT = (
    OUTPUT_DIR / "nike_normalized_observation_history.csv"
)

# Make the existing normalizer importable when this script
# is executed directly from the project root.
sys.path.insert(0, str(FUNDAMENTALS_DIR))

import normalize_financial_statements as normalizer


# ============================================================
# RAW DATA LOADING
# ============================================================

def load_inputs():
    if not CONFIG_PATH.exists():
        raise FileNotFoundError(
            f"Company configuration not found: {CONFIG_PATH}"
        )

    if not RAW_INPUT_PATH.exists():
        raise FileNotFoundError(
            f"Raw SEC data not found: {RAW_INPUT_PATH}"
        )

    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    raw = pd.read_csv(RAW_INPUT_PATH)

    required_columns = [
        "ticker",
        "section",
        "metric",
        "unit",
        "value",
        "period_start",
        "period_end",
        "fiscal_year",
        "form",
        "filed_date",
        "accession_number",
        "xbrl_tag",
    ]

    missing = [
        column
        for column in required_columns
        if column not in raw.columns
    ]

    if missing:
        raise ValueError(
            f"Raw SEC data is missing columns: {missing}"
        )

    raw["filed_date"] = pd.to_datetime(
        raw["filed_date"],
        errors="coerce",
    )

    raw["period_start"] = pd.to_datetime(
        raw["period_start"],
        errors="coerce",
    )

    raw["period_end"] = pd.to_datetime(
        raw["period_end"],
        errors="coerce",
    )

    if raw["filed_date"].isna().any():
        raise ValueError(
            "Raw SEC data contains missing or invalid filing dates."
        )

    return config, raw


# ============================================================
# RAW OBSERVATION HISTORY
# ============================================================

def create_raw_observation_history(raw):
    """
    Preserve all raw filing-level observations.

    Each observation retains its original filing metadata.
    """

    data = raw.copy()

    data["available_date"] = data["filed_date"]

    data["is_derived"] = False

    data["calculation_method"] = "direct_sec_observation"

    identity_columns = [
        "ticker",
        "metric",
        "unit",
        "period_start",
        "period_end",
        "accession_number",
        "xbrl_tag",
    ]

    data["observation_id"] = data.apply(
        lambda row: create_observation_id(
            row,
            identity_columns,
        ),
        axis=1,
    )

    if data["observation_id"].duplicated().any():
        raise ValueError(
            "Duplicate raw observation IDs detected."
        )

    return data


# ============================================================
# OBSERVATION IDENTIFIERS
# ============================================================

def create_observation_id(row, columns):
    """
    Generate a deterministic identifier for an observation.
    """

    values = []

    for column in columns:
        value = row.get(column, "")

        if pd.isna(value):
            value = ""

        values.append(str(value))

    identity = "|".join(values)

    return hashlib.sha256(
        identity.encode("utf-8")
    ).hexdigest()


# ============================================================
# FILING METADATA
# ============================================================

def build_filing_metadata(raw):
    """
    Build one metadata record per SEC accession number.
    """

    metadata = raw[
        [
            "accession_number",
            "filed_date",
            "fiscal_year",
            "form",
        ]
    ].drop_duplicates(
        subset=["accession_number"]
    )

    metadata = metadata.dropna(
        subset=["accession_number"]
    )

    return metadata.set_index(
        "accession_number"
    ).to_dict("index")


def parse_source_accessions(row):
    """
    Extract all filing accessions used by a normalized record.
    """

    value = row.get(
        "calculation_source_accession_numbers",
        "",
    )

    if pd.isna(value) or not str(value).strip():
        value = row.get("accession_number", "")

    if pd.isna(value) or not str(value).strip():
        return []

    return list(
        dict.fromkeys(
            accession.strip()
            for accession in str(value).split(";")
            if accession.strip()
        )
    )


# ============================================================
# AVAILABILITY AND SOURCE LINEAGE
# ============================================================

def enrich_normalized_observations(
    normalized,
    filing_metadata,
):
    """
    Add filing-vintage metadata and calculate availability.

    For a derived observation, available_date is the latest
    filing date among all source accessions.
    """

    if normalized.empty:
        return normalized

    data = normalized.copy()

    available_dates = []
    source_filing_dates = []
    source_filing_years = []
    source_forms = []
    filing_fiscal_years = []
    derived_flags = []

    for _, row in data.iterrows():

        accessions = parse_source_accessions(row)

        if not accessions:
            raise ValueError(
                "Normalized observation has no source accession."
            )

        missing_accessions = [
            accession
            for accession in accessions
            if accession not in filing_metadata
        ]

        if missing_accessions:
            raise ValueError(
                "Source accessions missing from filing metadata: "
                + ", ".join(missing_accessions)
            )

        source_records = [
            filing_metadata[accession]
            for accession in accessions
        ]

        dates = [
            pd.Timestamp(record["filed_date"])
            for record in source_records
        ]

        available_dates.append(max(dates))

        source_filing_dates.append(
            ";".join(
                sorted({
                    date.strftime("%Y-%m-%d")
                    for date in dates
                })
            )
        )

        source_filing_years.append(
            ";".join(
                dict.fromkeys(
                    str(record["fiscal_year"])
                    for record in source_records
                    if pd.notna(record["fiscal_year"])
                )
            )
        )

        source_forms.append(
            ";".join(
                dict.fromkeys(
                    str(record["form"])
                    for record in source_records
                    if pd.notna(record["form"])
                )
            )
        )

        primary_accession = row.get(
            "accession_number",
            "",
        )

        primary_metadata = filing_metadata.get(
            primary_accession
        )

        if primary_metadata is None:
            raise ValueError(
                "Primary accession missing from filing metadata: "
                f"{primary_accession}"
            )

        filing_fiscal_years.append(
            primary_metadata["fiscal_year"]
        )

        derived_flags.append(
            row["calculation_method"] in [
                "cumulative_difference",
                "annual_minus_first_three_quarters",
            ]
        )

    data["available_date"] = available_dates

    data["source_filing_dates"] = source_filing_dates

    data["source_filing_fiscal_years"] = source_filing_years

    data["source_forms"] = source_forms

    data["filing_fiscal_year"] = filing_fiscal_years

    data["is_derived"] = derived_flags

    data["observation_id"] = data.apply(
        lambda row: create_observation_id(
            row,
            [
                "ticker",
                "metric",
                "unit",
                "period_start",
                "period_end",
                "calculation_method",
                "calculation_source_accession_numbers",
                "value",
            ],
        ),
        axis=1,
    )

    return data


# ============================================================
# HISTORICAL NORMALIZATION
# ============================================================

def build_historical_snapshots(config, raw):
    """
    Re-run the existing normalizer using successive filing-date
    snapshots.

    Every snapshot contains only SEC observations filed on or
    before that date.

    The resulting observations retain distinct filing vintages.
    """

    filing_dates = sorted(
        raw["filed_date"].dt.normalize().unique()
    )

    all_snapshots = []

    total_dates = len(filing_dates)

    print(
        f"\nDistinct filing dates to process: {total_dates}"
    )

    for index, snapshot_date in enumerate(
        filing_dates,
        start=1,
    ):

        snapshot_date = pd.Timestamp(snapshot_date)

        snapshot = raw[
            raw["filed_date"] <= snapshot_date
        ].copy()

        normalized = normalizer.normalize_all_statements(
            config,
            snapshot,
        )

        if normalized.empty:
            continue

        normalized["snapshot_date"] = snapshot_date

        all_snapshots.append(normalized)

        if index % 10 == 0 or index == total_dates:
            print(
                f"Processed {index}/{total_dates} filing dates "
                f"| Snapshot: {snapshot_date.date()} "
                f"| Normalized rows: {len(normalized):,}"
            )

    if not all_snapshots:
        return pd.DataFrame()

    return pd.concat(
        all_snapshots,
        ignore_index=True,
    )


# ============================================================
# HISTORY DEDUPLICATION
# ============================================================

def deduplicate_observation_history(data):
    """
    Remove repeated observations generated by later snapshots.

    Distinct filing accessions remain separate observations,
    even when their reported values are identical.
    """

    if data.empty:
        return data

    data = data.copy()

    if data["observation_id"].duplicated().any():
        data = data.drop_duplicates(
            subset=["observation_id"],
            keep="last",
        )

    return data.sort_values(
        [
            "ticker",
            "metric",
            "period_end",
            "available_date",
            "accession_number",
        ],
        na_position="last",
    ).reset_index(drop=True)


# ============================================================
# VALIDATION
# ============================================================

def validate_observation_history(data, raw):
    print("\n" + "=" * 70)
    print("NORMALIZED OBSERVATION HISTORY VALIDATION")
    print("=" * 70)

    if data.empty:
        raise ValueError(
            "Normalized observation history is empty."
        )

    if data["observation_id"].duplicated().any():
        raise ValueError(
            "Duplicate normalized observation IDs detected."
        )

    if data["available_date"].isna().any():
        raise ValueError(
            "Some normalized observations have no available_date."
        )

    if (
        data["available_date"] < data["filed_date"]
    ).any():
        raise ValueError(
            "An observation has an availability date earlier "
            "than its primary filing date."
        )

    # --------------------------------------------------------
    # Validate source availability.
    # --------------------------------------------------------

    derived = data[data["is_derived"]].copy()

    if not derived.empty:
        if (
            derived["available_date"] < derived["filed_date"]
        ).any():
            raise ValueError(
                "Derived observation availability is invalid."
            )

    print(
        "Unique normalized observations:",
        data["observation_id"].nunique(),
    )

    print(
        "Direct observations:",
        (~data["is_derived"]).sum(),
    )

    print(
        "Derived observations:",
        data["is_derived"].sum(),
    )

    # --------------------------------------------------------
    # FY2016 operating cash flow revision test.
    # --------------------------------------------------------

    fy2016_cfo = data[
        (data["metric"] == "operating_cash_flow")
        & (data["period_start"] == pd.Timestamp("2015-06-01"))
        & (data["period_end"] == pd.Timestamp("2016-05-31"))
        & (data["fiscal_period"] == "FY")
        & (data["unit"] == "USD")
    ].copy()

    fy2016_cfo = fy2016_cfo.sort_values(
        "available_date"
    )

    print("\nFY2016 OPERATING CASH FLOW HISTORY")

    if fy2016_cfo.empty:
        raise ValueError(
            "FY2016 operating cash flow history was not found."
        )

    print(
        fy2016_cfo[
            [
                "value",
                "filed_date",
                "available_date",
                "filing_fiscal_year",
                "accession_number",
            ]
        ].to_string(index=False)
    )

    expected = {
        "2016-07-21": 3_096_000_000,
        "2017-07-20": 3_096_000_000,
        "2018-07-25": 3_399_000_000,
    }

    actual = {
        pd.Timestamp(row.available_date).strftime("%Y-%m-%d"):
        float(row.value)
        for row in fy2016_cfo.itertuples()
    }

    for date, expected_value in expected.items():

        if actual.get(date) != expected_value:
            raise ValueError(
                "FY2016 CFO vintage validation failed. "
                f"Date {date}: expected {expected_value}, "
                f"got {actual.get(date)}"
            )

    print("\nFY2016 revision test: PASSED")

    # --------------------------------------------------------
    # Verify the 2018 revision is not available earlier.
    # --------------------------------------------------------

    revised = fy2016_cfo[
        fy2016_cfo["value"] == 3_399_000_000
    ]

    if revised.empty:
        raise ValueError(
            "Revised FY2016 CFO observation is missing."
        )

    revision_date = revised["available_date"].min()

    if revision_date != pd.Timestamp("2018-07-25"):
        raise ValueError(
            "Unexpected FY2016 revision availability date."
        )

    print(
        "FY2016 revision availability test: PASSED"
    )


# ============================================================
# EXPORT
# ============================================================

def save_outputs(raw_history, normalized_history):
    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    raw_history.to_csv(
        RAW_HISTORY_OUTPUT,
        index=False,
        date_format="%Y-%m-%d",
    )

    normalized_history.to_csv(
        NORMALIZED_HISTORY_OUTPUT,
        index=False,
        date_format="%Y-%m-%d",
    )

    print("\n" + "=" * 70)
    print("HISTORY FILES SAVED")
    print("=" * 70)

    print(
        "Raw observation history:",
        RAW_HISTORY_OUTPUT.name,
    )

    print(
        "Normalized observation history:",
        NORMALIZED_HISTORY_OUTPUT.name,
    )


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("BUILDING VINTAGE-AWARE FINANCIAL OBSERVATION HISTORY")
    print("=" * 70)

    config, raw = load_inputs()

    print(
        f"\nRaw SEC observations: {len(raw):,}"
    )

    print(
        "Raw filing date range:",
        raw["filed_date"].min().date(),
        "to",
        raw["filed_date"].max().date(),
    )

    # Build and preserve the raw observation history.
    raw_history = create_raw_observation_history(raw)

    # Build accession-level filing metadata.
    filing_metadata = build_filing_metadata(raw)

    # Re-run the existing normalizer on historical snapshots.
    print("\nBuilding historical normalized snapshots...")

    snapshots = build_historical_snapshots(
        config,
        raw,
    )

    if snapshots.empty:
        raise ValueError(
            "No normalized observations were generated."
        )

    print(
        "\nTotal observations across snapshots:",
        f"{len(snapshots):,}",
    )

    # Calculate availability from all source accessions.
    enriched = enrich_normalized_observations(
        snapshots,
        filing_metadata,
    )

    # Remove repeated observations across snapshots.
    history = deduplicate_observation_history(
        enriched
    )

    print(
        "Unique normalized history observations:",
        f"{len(history):,}",
    )

    # Run integrity tests.
    validate_observation_history(
        history,
        raw,
    )

    # Save separate raw and normalized history datasets.
    save_outputs(
        raw_history,
        history,
    )

    print("\n" + "=" * 70)
    print("OBSERVATION HISTORY BUILD COMPLETED")
    print("=" * 70)

    print(
        "Raw observations:",
        f"{len(raw_history):,}",
    )

    print(
        "Normalized history observations:",
        f"{len(history):,}",
    )

    print(
        "Distinct metrics:",
        history["metric"].nunique(),
    )

    print(
        "Availability date range:",
        history["available_date"].min().date(),
        "to",
        history["available_date"].max().date(),
    )


if __name__ == "__main__":
    main()
