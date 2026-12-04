
import calendar
from pathlib import Path

import pandas as pd
import yaml

from accounting_basis_selector import (
    select_consistent_basis_observations,
)
# ==================================================
# PATHS AND CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

CONFIG_PATH = PROJECT_ROOT / "config" / "financial_tags.yaml"

INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_all_financial_facts.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"


# ==================================================
# LOAD INPUTS
# ==================================================

def load_inputs():
    with open(CONFIG_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file)

    data = pd.read_csv(INPUT_PATH)

    return config, data


# ==================================================
# FISCAL CALENDAR
# ==================================================

def get_fiscal_calendar(config):
    fiscal_year_end = config["company"].get(
        "fiscal_year_end", "May"
    )

    end_month = list(calendar.month_name).index(fiscal_year_end)
    start_month = (end_month % 12) + 1

    return start_month, end_month


def get_fiscal_year(date, end_month):
    if date.month <= end_month:
        return date.year

    return date.year + 1


def get_fiscal_period(date, start_month):
    months_from_start = (date.month - start_month) % 12
    quarter = (months_from_start // 3) + 1

    return f"Q{quarter}"


def get_fiscal_year_start(fiscal_year, end_month):
    start_month = (end_month % 12) + 1

    if start_month == 1:
        return pd.Timestamp(fiscal_year, 1, 1)

    return pd.Timestamp(fiscal_year - 1, start_month, 1)


def get_quarter_dates(fiscal_year_start, quarter_number):
    """
    Return the standalone start and end dates for a fiscal quarter.

    Quarter periods are treated as inclusive:
    Q1: fiscal year start through three months minus one day.
    Q2: three through six months minus one day.
    Q3: six through nine months minus one day.
    Q4: nine through twelve months minus one day.
    """

    quarter_start = (
        fiscal_year_start
        + pd.DateOffset(months=3 * (quarter_number - 1))
    )

    quarter_end = (
        fiscal_year_start
        + pd.DateOffset(months=3 * quarter_number)
        - pd.Timedelta(days=1)
    )

    return quarter_start, quarter_end


# ==================================================
# SOURCE OBSERVATION SELECTION
# ==================================================

def select_latest_duration_observations(data):
    """
    For each metric and reporting period, retain the latest-known
    filing observation.

    Filing metadata remains attached to each observation.
    """

    data = data.copy()

    data["period_start"] = pd.to_datetime(
        data["period_start"], errors="coerce"
    )

    data["period_end"] = pd.to_datetime(
        data["period_end"], errors="coerce"
    )

    data["filed_date"] = pd.to_datetime(
        data["filed_date"], errors="coerce"
    )

    data = data.dropna(
        subset=["period_start", "period_end", "value"]
    )

    data = data.sort_values(
        ["filed_date", "accession_number"]
    )

    data = data.drop_duplicates(
        subset=[
            "metric",
            "unit",
            "period_start",
            "period_end",
        ],
        keep="last",
    )

    return data


def select_latest_instant_observations(data):
    """
    For balance sheet metrics, select the latest-known
    observation for each metric and period-end date.
    """

    data = data.copy()

    data["period_end"] = pd.to_datetime(
        data["period_end"], errors="coerce"
    )

    data["filed_date"] = pd.to_datetime(
        data["filed_date"], errors="coerce"
    )

    data = data.dropna(
        subset=["period_end", "value"]
    )

    data = data.sort_values(
        ["filed_date", "accession_number"]
    )

    data = data.drop_duplicates(
        subset=["metric", "unit", "period_end"],
        keep="last",
    )

    return data


# ==================================================
# SOURCE LINEAGE
# ==================================================

def unique_source_values(source_rows, column):
    """
    Collect unique source metadata from all observations
    used in a calculation.
    """

    values = []

    for row in source_rows:
        value = row.get(column, "")

        if pd.notna(value) and str(value).strip():
            value = str(value).strip()

            if value not in values:
                values.append(value)

    return ";".join(values)


# ==================================================
# NORMALIZED RECORD CREATION
# ==================================================

def make_normalized_record(
    source,
    fiscal_year,
    fiscal_period,
    value,
    period_type,
    calculation_method,
    period_start=None,
    period_end=None,
    calculation_sources=None,
):
    """
    Create a normalized observation.

    period_start and period_end describe the normalized
    reporting period.

    source_period_start and source_period_end preserve
    the original SEC observation period.

    calculation_sources records the observations used
    to calculate a derived value.
    """

    if calculation_sources is None:
        calculation_sources = [source]

    normalized_start = (
        period_start
        if period_start is not None
        else source.get("period_start", "")
    )

    normalized_end = (
        period_end
        if period_end is not None
        else source.get("period_end", "")
    )

    return {
        "ticker": source["ticker"],
        "section": source["section"],
        "metric": source["metric"],
        "metric_label": source["metric_label"],
        "status": source["status"],
        "unit": source["unit"],
        "value": value,

        "fiscal_year": fiscal_year,
        "fiscal_period": fiscal_period,
        "period_type": period_type,

        # Normalized reporting period.
        "period_start": normalized_start,
        "period_end": normalized_end,

        # Original source observation period.
        "source_period_start": source.get("period_start", ""),
        "source_period_end": source.get("period_end", ""),

        "form": source.get("form", ""),
        "filed_date": source.get("filed_date", ""),

        # Primary source observation.
        "accession_number": source.get(
            "accession_number", ""
        ),
        "xbrl_tag": source.get("xbrl_tag", ""),

        # Full lineage for calculations using multiple observations.
        "calculation_source_accession_numbers":
            unique_source_values(
                calculation_sources, "accession_number"
            ),

        "calculation_source_xbrl_tags":
            unique_source_values(
                calculation_sources, "xbrl_tag"
            ),

        "calculation_method": calculation_method,
    }


# ==================================================
# DURATION METRIC NORMALIZATION
# ==================================================

def normalize_duration_metric(
    metric_data,
    start_month,
    end_month,
):
    """
    Normalize annual and quarterly duration metrics.

    Supports:
    - Annual observations
    - Standalone quarterly observations
    - Cumulative six-month observations
    - Cumulative nine-month observations
    - Derived Q4 observations

    EPS is treated separately because cumulative EPS
    cannot be converted by simple subtraction.
    """

    metric_data = select_consistent_basis_observations(
        metric_data
    )

    metric_data = select_latest_duration_observations(
        metric_data
    )

    if metric_data.empty:
        return []

    metric_name = str(
        metric_data.iloc[0]["metric"]
    ).lower()

    is_eps = "eps" in metric_name

    metric_data["duration_days"] = (
        metric_data["period_end"]
        - metric_data["period_start"]
    ).dt.days

    metric_data["fiscal_year"] = (
        metric_data["period_end"].apply(
            lambda date: get_fiscal_year(
                date, end_month
            )
        )
    )

    normalized = []

    for fiscal_year, year_data in metric_data.groupby(
        "fiscal_year"
    ):

        fiscal_start = get_fiscal_year_start(
            int(fiscal_year), end_month
        )

        annual_rows = year_data[
            year_data["duration_days"].between(300, 380)
        ]

        annual = None

        if not annual_rows.empty:
            annual = annual_rows.sort_values(
                "filed_date"
            ).iloc[-1]

            normalized.append(
                make_normalized_record(
                    annual,
                    int(fiscal_year),
                    "FY",
                    annual["value"],
                    "annual",
                    "reported",
                )
            )

        # Identify standalone and cumulative quarters.
        direct_quarters = {}
        cumulative_quarters = {}

        for _, row in year_data.iterrows():

            start = row["period_start"]
            end = row["period_end"]
            days = row["duration_days"]

            if pd.isna(start) or pd.isna(end):
                continue

            quarter = get_fiscal_period(
                end, start_month
            )

            quarter_number = int(quarter[1])

            # Standalone quarterly duration: approximately 3 months.
            if 70 <= days <= 110:
                direct_quarters[quarter_number] = row

            # Cumulative six- or nine-month periods.
            elif start == fiscal_start:

                if 150 <= days <= 200:
                    cumulative_quarters[2] = row

                elif 240 <= days <= 290:
                    cumulative_quarters[3] = row

        quarter_values = {}
        quarter_source_rows = {}

        # --------------------------------------------------
        # Q1: directly reported standalone quarter.
        # --------------------------------------------------

        if 1 in direct_quarters:
            row = direct_quarters[1]

            quarter_values[1] = row["value"]
            quarter_source_rows[1] = [row]

            q_start, q_end = get_quarter_dates(
                fiscal_start, 1
            )

            normalized.append(
                make_normalized_record(
                    row,
                    int(fiscal_year),
                    "Q1",
                    row["value"],
                    "quarterly",
                    "reported_standalone",
                    period_start=q_start,
                    period_end=q_end,
                )
            )

        # --------------------------------------------------
        # Q2: standalone or cumulative difference.
        # --------------------------------------------------

        if 2 in direct_quarters:
            row = direct_quarters[2]

            quarter_values[2] = row["value"]
            quarter_source_rows[2] = [row]

            q_start, q_end = get_quarter_dates(
                fiscal_start, 2
            )

            normalized.append(
                make_normalized_record(
                    row,
                    int(fiscal_year),
                    "Q2",
                    row["value"],
                    "quarterly",
                    "reported_standalone",
                    period_start=q_start,
                    period_end=q_end,
                )
            )

        elif not is_eps and 2 in cumulative_quarters:
            row = cumulative_quarters[2]

            q1_value = quarter_values.get(1)

            if q1_value is not None:
                q2_value = row["value"] - q1_value

                quarter_values[2] = q2_value

                quarter_source_rows[2] = (
                    [row] + quarter_source_rows[1]
                )

                q_start, q_end = get_quarter_dates(
                    fiscal_start, 2
                )

                normalized.append(
                    make_normalized_record(
                        row,
                        int(fiscal_year),
                        "Q2",
                        q2_value,
                        "quarterly",
                        "cumulative_difference",
                        period_start=q_start,
                        period_end=q_end,
                        calculation_sources=(
                            quarter_source_rows[2]
                        ),
                    )
                )

        # --------------------------------------------------
        # Q3: standalone or cumulative difference.
        # --------------------------------------------------

        if 3 in direct_quarters:
            row = direct_quarters[3]

            quarter_values[3] = row["value"]
            quarter_source_rows[3] = [row]

            q_start, q_end = get_quarter_dates(
                fiscal_start, 3
            )

            normalized.append(
                make_normalized_record(
                    row,
                    int(fiscal_year),
                    "Q3",
                    row["value"],
                    "quarterly",
                    "reported_standalone",
                    period_start=q_start,
                    period_end=q_end,
                )
            )

        elif (
            not is_eps
            and 3 in cumulative_quarters
            and 2 in cumulative_quarters
        ):
            cumulative_9m = cumulative_quarters[3]
            cumulative_6m = cumulative_quarters[2]

            q3_value = (
                cumulative_9m["value"]
                - cumulative_6m["value"]
            )

            quarter_values[3] = q3_value

            quarter_source_rows[3] = [
                cumulative_9m,
                cumulative_6m,
            ]

            q_start, q_end = get_quarter_dates(
                fiscal_start, 3
            )

            normalized.append(
                make_normalized_record(
                    cumulative_9m,
                    int(fiscal_year),
                    "Q3",
                    q3_value,
                    "quarterly",
                    "cumulative_difference",
                    period_start=q_start,
                    period_end=q_end,
                    calculation_sources=(
                        quarter_source_rows[3]
                    ),
                )
            )

        # --------------------------------------------------
        # Q4: annual value minus Q1, Q2 and Q3.
        # EPS cannot be derived this way.
        # --------------------------------------------------

        if (
            annual is not None
            and not is_eps
            and all(q in quarter_values for q in [1, 2, 3])
        ):

            q4_value = (
                annual["value"]
                - sum(quarter_values.values())
            )

            q_start, q_end = get_quarter_dates(
                fiscal_start, 4
            )

            q4_sources = [annual]

            for quarter_number in [1, 2, 3]:
                q4_sources.extend(
                    quarter_source_rows[quarter_number]
                )

            normalized.append(
                make_normalized_record(
                    annual,
                    int(fiscal_year),
                    "Q4",
                    q4_value,
                    "quarterly",
                    "annual_minus_first_three_quarters",
                    period_start=q_start,
                    period_end=q_end,
                    calculation_sources=q4_sources,
                )
            )

    return normalized


# ==================================================
# INSTANT METRIC NORMALIZATION
# ==================================================

def normalize_instant_metric(
    metric_data,
    start_month,
    end_month,
):
    """
    Normalize balance sheet observations.

    Balance sheet values are point-in-time amounts.
    They must never be subtracted across quarters.
    """

    metric_data = select_latest_instant_observations(
        metric_data
    )

    normalized = []

    for _, row in metric_data.iterrows():

        end = row["period_end"]

        fiscal_year = get_fiscal_year(
            end, end_month
        )

        fiscal_period = get_fiscal_period(
            end, start_month
        )

        period_type = (
            "annual"
            if fiscal_period == "Q4"
            else "quarterly"
        )

        normalized.append(
            make_normalized_record(
                row,
                fiscal_year,
                fiscal_period,
                row["value"],
                period_type,
                "reported_period_end_value",
                period_start=row.get("period_start", ""),
                period_end=end,
            )
        )

    return normalized


# ==================================================
# BUILD NORMALIZED DATASET
# ==================================================

def normalize_all_statements(config, raw_data):

    start_month, end_month = get_fiscal_calendar(
        config
    )

    all_normalized = []

    sections = [
        "income_statement",
        "balance_sheet",
        "cash_flow",
    ]

    for section in sections:

        section_data = raw_data[
            raw_data["section"] == section
        ]

        for metric in section_data["metric"].dropna().unique():

            metric_data = section_data[
                section_data["metric"] == metric
            ]

            measurement = (
                "instant"
                if section == "balance_sheet"
                else "duration"
            )

            if measurement == "instant":
                records = normalize_instant_metric(
                    metric_data,
                    start_month,
                    end_month,
                )

            else:
                records = normalize_duration_metric(
                    metric_data,
                    start_month,
                    end_month,
                )

            all_normalized.extend(records)

    return pd.DataFrame(all_normalized)


# ==================================================
# PERIOD DATE VALIDATION
# ==================================================

def validate_quarter_dates(data):
    """
    Check that normalized quarterly duration observations
    represent approximately one quarter.

    Balance sheet observations are excluded because they
    are point-in-time values rather than duration values.
    """

    print("\n" + "=" * 65)
    print("QUARTERLY PERIOD DATE VALIDATION")
    print("=" * 65)

    quarterly = data[
        (data["period_type"] == "quarterly")
        & (data["section"].isin([
            "income_statement",
            "cash_flow",
        ]))
    ].copy()

    if quarterly.empty:
        print("No quarterly duration observations found.")
        return

    quarterly["period_start"] = pd.to_datetime(
        quarterly["period_start"], errors="coerce"
    )

    quarterly["period_end"] = pd.to_datetime(
        quarterly["period_end"], errors="coerce"
    )

    quarterly["period_days"] = (
        quarterly["period_end"]
        - quarterly["period_start"]
    ).dt.days + 1

    invalid = quarterly[
        ~quarterly["period_days"].between(85, 100)
    ]

    if invalid.empty:
        print(
            "All normalized quarterly duration periods "
            "are between 85 and 100 days."
        )
    else:
        print(
            f"WARNING: {len(invalid)} quarterly records "
            "have unexpected period lengths."
        )

        print(
            invalid[
                [
                    "metric",
                    "fiscal_year",
                    "fiscal_period",
                    "period_start",
                    "period_end",
                    "period_days",
                    "calculation_method",
                ]
            ].to_string(index=False)
        )

    print("\nQuarterly period length distribution:")

    print(
        quarterly["period_days"]
        .value_counts()
        .sort_index()
        .to_string()
    )


# ==================================================
# EXPORT STATEMENTS
# ==================================================

def export_statements(data):

    if data.empty:
        print("No normalized observations to export.")
        return

    for section in [
        "income_statement",
        "balance_sheet",
        "cash_flow",
    ]:

        section_data = data[
            data["section"] == section
        ]

        for period_type in ["annual", "quarterly"]:

            period_data = section_data[
                section_data["period_type"] == period_type
            ].copy()

            if period_data.empty:
                continue

            # Each metric becomes a column.
            wide_data = period_data.pivot_table(
                index=["fiscal_year", "fiscal_period"],
                columns="metric",
                values="value",
                aggfunc="first",
            ).reset_index()

            wide_data.columns.name = None

            filename = (
                f"nike_{section}_{period_type}.csv"
            )

            output_path = OUTPUT_DIR / filename

            wide_data.to_csv(
                output_path,
                index=False
            )

            print(f"Saved: {filename}")


# ==================================================
# RECONCILIATION
# ==================================================

def print_reconciliation(data):

    print("\n" + "=" * 65)
    print("ANNUAL VS QUARTERLY RECONCILIATION")
    print("=" * 65)

    duration_metrics = data[
        data["section"].isin([
            "income_statement",
            "cash_flow",
        ])
    ]

    for metric in duration_metrics["metric"].unique():

        metric_data = duration_metrics[
            duration_metrics["metric"] == metric
        ]

        annual_data = metric_data[
            metric_data["period_type"] == "annual"
        ]

        quarterly_data = metric_data[
            metric_data["period_type"] == "quarterly"
        ]

        for _, annual in annual_data.iterrows():

            year = annual["fiscal_year"]

            quarters = quarterly_data[
                quarterly_data["fiscal_year"] == year
            ]

            # Only use one observation per fiscal quarter.
            quarters = quarters.drop_duplicates(
                subset=["fiscal_period"],
                keep="last",
            )

            if not all(
                q in quarters["fiscal_period"].values
                for q in ["Q1", "Q2", "Q3", "Q4"]
            ):
                continue

            quarterly_sum = quarters["value"].sum()
            difference = annual["value"] - quarterly_sum

            print(
                f"{metric} | FY{year} | "
                f"Annual: {annual['value']:,.2f} | "
                f"Quarterly sum: {quarterly_sum:,.2f} | "
                f"Difference: {difference:,.2f}"
            )

    print(
        "\nNOTE: Reconciliation is a consistency check, not "
        "independent validation when Q4 is derived from "
        "annual value less Q1-Q3."
    )


# ==================================================
# MAIN
# ==================================================

def main():

    print("Loading configuration and extracted financial data...")

    config, raw_data = load_inputs()

    print(f"Raw observations: {len(raw_data)}")

    print("\nNormalizing financial statements...")

    normalized = normalize_all_statements(
        config,
        raw_data,
    )

    if normalized.empty:
        print("Normalization returned no observations.")
        return

    # Save the long-format dataset with source metadata.
    long_output = (
        OUTPUT_DIR / "nike_normalized_financial_facts.csv"
    )

    normalized.to_csv(
        long_output,
        index=False,
    )

    print(f"\nSaved normalized facts: {long_output.name}")

    # Export six wide statement datasets.
    export_statements(normalized)

    # Validate normalized quarterly date ranges.
    validate_quarter_dates(normalized)

    # Reconciliation checks.
    print_reconciliation(normalized)

    print("\n" + "=" * 65)
    print("NORMALIZATION COMPLETED")
    print("=" * 65)

    print(f"Normalized observations: {len(normalized)}")
    print(f"Output directory: {OUTPUT_DIR}")


if __name__ == "__main__":
    main()
