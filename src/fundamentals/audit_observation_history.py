
from pathlib import Path

import pandas as pd


# ============================================================
# PATHS
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_DIR = PROJECT_ROOT / "data" / "processed"

RAW_HISTORY_PATH = (
    DATA_DIR / "nike_raw_observation_history.csv"
)

NORMALIZED_HISTORY_PATH = (
    DATA_DIR / "nike_normalized_observation_history.csv"
)

OUTPUT_DIR = DATA_DIR


# ============================================================
# OUTPUT FILES
# ============================================================

SUMMARY_OUTPUT = (
    OUTPUT_DIR / "observation_history_audit_summary.csv"
)

LINEAGE_OUTPUT = (
    OUTPUT_DIR / "observation_history_lineage_errors.csv"
)

SAME_DAY_OUTPUT = (
    OUTPUT_DIR / "observation_history_same_day_ambiguities.csv"
)

VINTAGE_OUTPUT = (
    OUTPUT_DIR / "observation_vintage_comparison.csv"
)

CHANGES_OUTPUT = (
    OUTPUT_DIR / "observation_changed_values.csv"
)


# ============================================================
# CONFIGURATION
# ============================================================

ECONOMIC_PERIOD_KEYS = [
    "ticker",
    "metric",
    "unit",
    "period_start",
    "period_end",
    "fiscal_period",
    "period_type",
]

REQUIRED_NORMALIZED_COLUMNS = [
    "ticker",
    "metric",
    "unit",
    "value",
    "period_start",
    "period_end",
    "fiscal_period",
    "period_type",
    "filed_date",
    "available_date",
    "accession_number",
    "calculation_source_accession_numbers",
    "calculation_method",
    "observation_id",
    "is_derived",
]


# ============================================================
# LOADING
# ============================================================

def load_data():

    if not RAW_HISTORY_PATH.exists():
        raise FileNotFoundError(
            f"Raw history file not found: {RAW_HISTORY_PATH}"
        )

    if not NORMALIZED_HISTORY_PATH.exists():
        raise FileNotFoundError(
            "Normalized history file not found: "
            f"{NORMALIZED_HISTORY_PATH}"
        )

    raw = pd.read_csv(RAW_HISTORY_PATH)

    history = pd.read_csv(
        NORMALIZED_HISTORY_PATH
    )

    missing = [
        column
        for column in REQUIRED_NORMALIZED_COLUMNS
        if column not in history.columns
    ]

    if missing:
        raise ValueError(
            "Normalized history is missing required columns: "
            f"{missing}"
        )

    date_columns = [
        "period_start",
        "period_end",
        "filed_date",
        "available_date",
    ]

    for column in date_columns:
        history[column] = pd.to_datetime(
            history[column],
            errors="coerce",
        )

    for column in [
        "filed_date",
        "period_start",
        "period_end",
    ]:
        if column in raw.columns:
            raw[column] = pd.to_datetime(
                raw[column],
                errors="coerce",
            )

    history["value"] = pd.to_numeric(
        history["value"],
        errors="coerce",
    )

    return raw, history


# ============================================================
# ACCESSION METADATA
# ============================================================

def build_accession_metadata(raw):

    required = [
        "accession_number",
        "filed_date",
    ]

    missing = [
        column
        for column in required
        if column not in raw.columns
    ]

    if missing:
        raise ValueError(
            f"Raw history missing accession fields: {missing}"
        )

    metadata = raw[
        ["accession_number", "filed_date"]
    ].dropna(
        subset=["accession_number"]
    )

    # One accession should have one filing date.
    date_counts = (
        metadata.groupby("accession_number")["filed_date"]
        .nunique()
    )

    conflicting = date_counts[
        date_counts > 1
    ]

    if not conflicting.empty:
        raise ValueError(
            "Some accessions have conflicting filing dates: "
            f"{conflicting.index.tolist()[:10]}"
        )

    metadata = (
        metadata.groupby("accession_number")["filed_date"]
        .max()
        .to_dict()
    )

    return metadata


# ============================================================
# SOURCE ACCESSION PARSING
# ============================================================

def parse_source_accessions(row):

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
            item.strip()
            for item in str(value).split(";")
            if item.strip()
        )
    )


# ============================================================
# 1. BASIC UNIQUENESS CHECKS
# ============================================================

def audit_uniqueness(history):

    results = []

    duplicate_ids = history[
        history["observation_id"].duplicated(
            keep=False
        )
    ]

    results.append({
        "check": "unique_observation_ids",
        "status": (
            "PASS" if duplicate_ids.empty else "FAIL"
        ),
        "observations_tested": len(history),
        "exceptions": len(duplicate_ids),
        "details": (
            "Every normalized observation should have "
            "a unique observation_id."
        ),
    })

    # A normalized history can legitimately contain multiple
    # vintages for the same economic period. Therefore, do not
    # test uniqueness using only metric and period.
    #
    # The observation ID is the intended identity key.

    return results


# ============================================================
# 2. AVAILABILITY DATE CHECKS
# ============================================================

def audit_availability(history):

    results = []

    missing_available = history[
        history["available_date"].isna()
    ]

    results.append({
        "check": "available_date_present",
        "status": (
            "PASS" if missing_available.empty else "FAIL"
        ),
        "observations_tested": len(history),
        "exceptions": len(missing_available),
        "details": (
            "Every normalized observation must have "
            "an availability date."
        ),
    })

    invalid_order = history[
        history["available_date"].notna()
        & history["filed_date"].notna()
        & (
            history["available_date"]
            < history["filed_date"]
        )
    ]

    results.append({
        "check": "availability_not_before_primary_filing",
        "status": (
            "PASS" if invalid_order.empty else "FAIL"
        ),
        "observations_tested": len(history),
        "exceptions": len(invalid_order),
        "details": (
            "An observation cannot be available before "
            "its primary filing date."
        ),
    })

    return results


# ============================================================
# 3. SOURCE LINEAGE CHECKS
# ============================================================

def audit_source_lineage(history, accession_metadata):

    errors = []

    calculated_available_dates = []

    for index, row in history.iterrows():

        accessions = parse_source_accessions(row)

        if not accessions:
            errors.append({
                "row_index": index,
                "ticker": row["ticker"],
                "metric": row["metric"],
                "period_end": row["period_end"],
                "error_type": "missing_source_accession",
                "details": (
                    "No source accession was recorded."
                ),
            })

            calculated_available_dates.append(pd.NaT)
            continue

        missing_accessions = [
            accession
            for accession in accessions
            if accession not in accession_metadata
        ]

        if missing_accessions:
            errors.append({
                "row_index": index,
                "ticker": row["ticker"],
                "metric": row["metric"],
                "period_end": row["period_end"],
                "error_type": "unknown_source_accession",
                "details": ";".join(missing_accessions),
            })

            calculated_available_dates.append(pd.NaT)
            continue

        source_dates = [
            accession_metadata[accession]
            for accession in accessions
        ]

        expected_available_date = max(source_dates)

        calculated_available_dates.append(
            expected_available_date
        )

        actual_available_date = row["available_date"]

        if (
            pd.isna(actual_available_date)
            or actual_available_date
            != expected_available_date
        ):
            errors.append({
                "row_index": index,
                "ticker": row["ticker"],
                "metric": row["metric"],
                "period_end": row["period_end"],
                "error_type": "incorrect_available_date",
                "details": (
                    f"Recorded: {actual_available_date}; "
                    f"Expected: {expected_available_date}"
                ),
            })

    lineage_errors = pd.DataFrame(errors)

    results = [
        {
            "check": "source_accession_integrity",
            "status": (
                "PASS" if lineage_errors.empty else "FAIL"
            ),
            "observations_tested": len(history),
            "exceptions": len(lineage_errors),
            "details": (
                "Every source accession must exist in raw "
                "filing history, and available_date must equal "
                "the latest source filing date."
            ),
        }
    ]

    return results, lineage_errors


# ============================================================
# 4. SAME-DAY FILING AMBIGUITIES
# ============================================================

def identify_same_day_ambiguities(history):

    group_columns = (
        ECONOMIC_PERIOD_KEYS
        + ["available_date"]
    )

    data = history.copy()

    # We are checking whether multiple primary filing
    # accessions report the same economic observation
    # on the same calendar date.
    grouped = (
        data.groupby(
            group_columns,
            dropna=False,
        )
        .agg(
            accession_count=(
                "accession_number",
                "nunique",
            ),
            accessions=(
                "accession_number",
                lambda values: ";".join(
                    sorted(set(values.dropna().astype(str)))
                ),
            ),
            observation_count=(
                "observation_id",
                "count",
            ),
        )
        .reset_index()
    )

    ambiguities = grouped[
        grouped["accession_count"] > 1
    ].copy()

    if not ambiguities.empty:
        ambiguities["issue"] = (
            "Multiple primary accessions share the same "
            "economic period and filing date. Intraday "
            "ordering cannot be established from date-only data."
        )

    return ambiguities


# ============================================================
# 5. BUILD FILING VINTAGE COMPARISON
# ============================================================

def build_vintage_comparison(history):

    data = history.copy()

    data = data.dropna(
        subset=[
            "available_date",
            "value",
        ]
    )

    data = data.sort_values(
        ECONOMIC_PERIOD_KEYS
        + [
            "available_date",
            "accession_number",
        ],
        na_position="last",
    )

    records = []

    for key, group in data.groupby(
        ECONOMIC_PERIOD_KEYS,
        dropna=False,
        sort=False,
    ):

        group = group.sort_values(
            [
                "available_date",
                "accession_number",
            ]
        )

        first = group.iloc[0]
        latest = group.iloc[-1]

        first_value = float(first["value"])
        latest_value = float(latest["value"])

        changed = not (
            abs(first_value - latest_value)
            <= max(
                1e-9,
                abs(first_value) * 1e-10,
            )
        )

        if first_value != 0:
            percentage_change = (
                (latest_value - first_value)
                / abs(first_value)
            ) * 100
        else:
            percentage_change = None

        same_day_tie = (
            group["available_date"].nunique()
            < group["accession_number"].nunique()
        )

        record = dict(
            zip(
                ECONOMIC_PERIOD_KEYS,
                key if isinstance(key, tuple) else (key,),
            )
        )

        record.update({
            "vintage_count": len(group),
            "first_available_date": first["available_date"],
            "first_filed_date": first["filed_date"],
            "first_value": first_value,
            "first_accession": first["accession_number"],
            "latest_available_date": latest["available_date"],
            "latest_filed_date": latest["filed_date"],
            "latest_value": latest_value,
            "latest_accession": latest["accession_number"],
            "absolute_change": latest_value - first_value,
            "percentage_change": percentage_change,
            "value_changed": changed,
            "same_day_ordering_ambiguity": same_day_tie,
            "first_calculation_method": first["calculation_method"],
            "latest_calculation_method": latest["calculation_method"],
        })

        records.append(record)

    return pd.DataFrame(records)


# ============================================================
# 6. CHANGED VALUE DETECTION
# ============================================================

def identify_changed_values(vintage_comparison):

    if vintage_comparison.empty:
        return vintage_comparison

    changed = vintage_comparison[
        vintage_comparison["value_changed"]
    ].copy()

    changed = changed.sort_values(
        [
            "latest_available_date",
            "metric",
        ]
    )

    changed["investigation_status"] = (
        "REQUIRES_REVIEW"
    )

    changed["interpretation_note"] = (
        "A changed value is not automatically a restatement. "
        "Review the relevant SEC filings and accounting notes."
    )

    return changed


# ============================================================
# 7. DERIVED OBSERVATION CHECKS
# ============================================================

def audit_derived_observations(history):

    derived = history[
        history["is_derived"].astype(str).str.lower()
        .isin(["true", "1"])
    ].copy()

    errors = []

    allowed_methods = {
        "cumulative_difference",
        "annual_minus_first_three_quarters",
    }

    for index, row in derived.iterrows():

        method = row["calculation_method"]

        if method not in allowed_methods:
            errors.append({
                "row_index": index,
                "metric": row["metric"],
                "period_end": row["period_end"],
                "error_type": "unexpected_derived_method",
                "details": str(method),
            })

        if not parse_source_accessions(row):
            errors.append({
                "row_index": index,
                "metric": row["metric"],
                "period_end": row["period_end"],
                "error_type": "derived_without_lineage",
                "details": (
                    "Derived observation has no source accessions."
                ),
            })

    error_df = pd.DataFrame(errors)

    result = {
        "check": "derived_observation_lineage",
        "status": (
            "PASS" if error_df.empty else "FAIL"
        ),
        "observations_tested": len(derived),
        "exceptions": len(error_df),
        "details": (
            "Derived observations must have an expected "
            "calculation method and source accessions."
        ),
    }

    return result, error_df


# ============================================================
# 8. SUMMARY
# ============================================================

def build_summary(
    raw,
    history,
    check_results,
    same_day_ambiguities,
    vintage_comparison,
    changed_values,
):

    summary = pd.DataFrame(check_results)

    additional = [
        {
            "check": "raw_observation_count",
            "status": "INFO",
            "observations_tested": len(raw),
            "exceptions": 0,
            "details": "Raw filing-level observation count.",
        },
        {
            "check": "normalized_observation_count",
            "status": "INFO",
            "observations_tested": len(history),
            "exceptions": 0,
            "details": "Unique normalized vintage observation count.",
        },
        {
            "check": "same_day_filing_ambiguities",
            "status": (
                "REVIEW"
                if not same_day_ambiguities.empty
                else "PASS"
            ),
            "observations_tested": len(history),
            "exceptions": len(same_day_ambiguities),
            "details": (
                "Multiple primary accessions for the same "
                "economic observation and availability date."
            ),
        },
        {
            "check": "changed_values_across_vintages",
            "status": "INFO",
            "observations_tested": len(vintage_comparison),
            "exceptions": len(changed_values),
            "details": (
                "Metric-period combinations where first-filed "
                "and latest-filed values differ."
            ),
        },
    ]

    summary = pd.concat(
        [
            summary,
            pd.DataFrame(additional),
        ],
        ignore_index=True,
    )

    return summary


# ============================================================
# EXPORT
# ============================================================

def export_outputs(
    summary,
    lineage_errors,
    same_day_ambiguities,
    vintage_comparison,
    changed_values,
):

    summary.to_csv(
        SUMMARY_OUTPUT,
        index=False,
    )

    lineage_errors.to_csv(
        LINEAGE_OUTPUT,
        index=False,
    )

    same_day_ambiguities.to_csv(
        SAME_DAY_OUTPUT,
        index=False,
    )

    vintage_comparison.to_csv(
        VINTAGE_OUTPUT,
        index=False,
    )

    changed_values.to_csv(
        CHANGES_OUTPUT,
        index=False,
    )

    print("\nAudit files saved:")

    for path in [
        SUMMARY_OUTPUT,
        LINEAGE_OUTPUT,
        SAME_DAY_OUTPUT,
        VINTAGE_OUTPUT,
        CHANGES_OUTPUT,
    ]:
        print(f"  {path.name}")


# ============================================================
# MAIN
# ============================================================

def main():

    print("=" * 70)
    print("POINT-IN-TIME OBSERVATION HISTORY AUDIT")
    print("=" * 70)

    raw, history = load_data()

    print(
        f"\nRaw observations: {len(raw):,}"
    )

    print(
        f"Normalized history observations: {len(history):,}"
    )

    accession_metadata = build_accession_metadata(raw)

    # 1. Uniqueness
    check_results = audit_uniqueness(history)

    # 2. Availability
    check_results.extend(
        audit_availability(history)
    )

    # 3. Source lineage
    lineage_results, lineage_errors = audit_source_lineage(
        history,
        accession_metadata,
    )

    check_results.extend(lineage_results)

    # 4. Same-day ambiguities
    same_day_ambiguities = identify_same_day_ambiguities(
        history
    )

    # 5. Vintage comparison
    vintage_comparison = build_vintage_comparison(
        history
    )

    # 6. Changed values
    changed_values = identify_changed_values(
        vintage_comparison
    )

    # 7. Derived observations
    derived_result, derived_errors = (
        audit_derived_observations(history)
    )

    check_results.append(derived_result)

    # Combine lineage and derived errors for review.
    if not derived_errors.empty:
        derived_errors["error_type"] = (
            "derived_" + derived_errors["error_type"]
        )

    all_lineage_errors = pd.concat(
        [
            lineage_errors,
            derived_errors,
        ],
        ignore_index=True,
        sort=False,
    )

    # 8. Summary
    summary = build_summary(
        raw,
        history,
        check_results,
        same_day_ambiguities,
        vintage_comparison,
        changed_values,
    )

    # Export
    export_outputs(
        summary,
        all_lineage_errors,
        same_day_ambiguities,
        vintage_comparison,
        changed_values,
    )

    # Console report
    print("\n" + "=" * 70)
    print("AUDIT RESULTS")
    print("=" * 70)

    print(
        summary[
            [
                "check",
                "status",
                "observations_tested",
                "exceptions",
            ]
        ].to_string(index=False)
    )

    print("\nChanged metric-period values:", len(changed_values))

    print(
        "Same-day ambiguities:",
        len(same_day_ambiguities),
    )

    print(
        "Lineage errors:",
        len(all_lineage_errors),
    )

    failures = summary[
        summary["status"] == "FAIL"
    ]

    print("\n" + "=" * 70)

    if failures.empty:
        print("CRITICAL AUDIT CHECKS: PASSED")
    else:
        print("CRITICAL AUDIT CHECKS: FAILED")
        print(
            failures[
                ["check", "exceptions"]
            ].to_string(index=False)
        )

    print("=" * 70)


if __name__ == "__main__":
    main()
