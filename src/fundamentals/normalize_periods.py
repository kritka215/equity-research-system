
import pandas as pd
from pathlib import Path


# ==================================================
# 1. PROJECT CONFIGURATION
# ==================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_financial_facts.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"


# ==================================================
# 2. LOAD EXTRACTED FINANCIAL DATA
# ==================================================

def load_financial_facts(file_path: Path) -> pd.DataFrame:
    """
    Load extracted SEC financial observations.
    """

    df = pd.read_csv(file_path)

    df["period_start"] = pd.to_datetime(df["period_start"])
    df["period_end"] = pd.to_datetime(df["period_end"])
    df["filed_date"] = pd.to_datetime(df["filed_date"])

    return df


# ==================================================
# 3. SELECT ANNUAL REVENUE OBSERVATIONS
# ==================================================

def get_annual_revenue(df: pd.DataFrame) -> pd.DataFrame:
    """
    Select the latest available 10-K observation
    for each annual reporting period.
    """

    annual = df[
        (df["form"] == "10-K")
        & (df["fiscal_period"] == "FY")
    ].copy()

    annual["duration_days"] = (
        annual["period_end"] - annual["period_start"]
    ).dt.days

    # Exclude observations that are not approximately annual.
    annual = annual[
        annual["duration_days"].between(350, 380)
    ]

    # Keep the latest filed observation for each annual period.
    annual = annual.sort_values("filed_date")

    annual = annual.drop_duplicates(
        subset=["period_start", "period_end", "unit"],
        keep="last",
    )

    annual = annual.sort_values("period_end")

    return annual.reset_index(drop=True)


# ==================================================
# 4. SELECT CUMULATIVE QUARTERLY OBSERVATIONS
# ==================================================

def get_cumulative_quarters(df: pd.DataFrame) -> pd.DataFrame:
    """
    Select cumulative Q1, Q2 and Q3 revenue observations.

    Q1: approximately 3 months
    Q2: approximately 6 months
    Q3: approximately 9 months
    """

    quarterly = df[
        (df["form"] == "10-Q")
        & (df["fiscal_period"].isin(["Q1", "Q2", "Q3"]))
    ].copy()

    quarterly["duration_days"] = (
        quarterly["period_end"] - quarterly["period_start"]
    ).dt.days

    # Identify cumulative reporting periods by duration.
    quarterly = quarterly[
        (
            (quarterly["fiscal_period"] == "Q1")
            & quarterly["duration_days"].between(70, 110)
        )
        |
        (
            (quarterly["fiscal_period"] == "Q2")
            & quarterly["duration_days"].between(160, 200)
        )
        |
        (
            (quarterly["fiscal_period"] == "Q3")
            & quarterly["duration_days"].between(250, 290)
        )
    ].copy()

    # Retain the latest filing for each reporting period.
    quarterly = quarterly.sort_values("filed_date")

    quarterly = quarterly.drop_duplicates(
        subset=["period_start", "period_end", "unit"],
        keep="last",
    )

    return quarterly.reset_index(drop=True)


# ==================================================
# 5. DERIVE STANDALONE QUARTERLY REVENUE
# ==================================================

def build_quarterly_revenue(
    annual: pd.DataFrame,
    cumulative: pd.DataFrame,
) -> pd.DataFrame:
    """
    Convert cumulative quarterly revenue into standalone
    Q1, Q2 and Q3 revenue.

    Derive Q4 using annual revenue minus cumulative Q3.

    Preserve source filing metadata and assign correct
    standalone reporting dates.
    """

    quarterly_records = []

    for _, annual_row in annual.iterrows():

        fiscal_start = annual_row["period_start"]
        fiscal_end = annual_row["period_end"]

        # Match cumulative observations to the annual period.
        matching = cumulative[
            (cumulative["period_start"] == fiscal_start)
            & (cumulative["period_end"] <= fiscal_end)
            & (cumulative["unit"] == annual_row["unit"])
        ].copy()

        matching = matching.sort_values("period_end")

        selected = {}

        # Select cumulative Q1, Q2 and Q3 observations.
        for quarter in ["Q1", "Q2", "Q3"]:

            candidates = matching[
                matching["fiscal_period"] == quarter
            ]

            if candidates.empty:
                selected = {}
                break

            selected[quarter] = candidates.iloc[-1]

        # Skip fiscal years with missing quarterly observations.
        if not selected:

            print(
                f"Skipping incomplete fiscal year ending "
                f"{fiscal_end.date()}"
            )

            continue

        q1 = selected["Q1"]
        q2 = selected["Q2"]
        q3 = selected["Q3"]

        # Validate chronological sequence.
        if not (
            q1["period_end"] < q2["period_end"] < q3["period_end"]
        ):

            print(
                f"Invalid quarter sequence for "
                f"{fiscal_end.date()}"
            )

            continue

        # Validate common fiscal-year starting date.
        if not (
            q1["period_start"] == fiscal_start
            and q2["period_start"] == fiscal_start
            and q3["period_start"] == fiscal_start
        ):

            print(
                f"Inconsistent fiscal-year start for "
                f"{fiscal_end.date()}"
            )

            continue

        # ----------------------------------------------
        # Calculate standalone quarterly revenue
        # ----------------------------------------------

        standalone_values = {
            "Q1": q1["value"],
            "Q2": q2["value"] - q1["value"],
            "Q3": q3["value"] - q2["value"],
            "Q4": annual_row["value"] - q3["value"],
        }

        # ----------------------------------------------
        # Assign standalone reporting dates
        # ----------------------------------------------

        standalone_dates = {

            "Q1": (
                q1["period_start"],
                q1["period_end"],
            ),

            "Q2": (
                q1["period_end"] + pd.Timedelta(days=1),
                q2["period_end"],
            ),

            "Q3": (
                q2["period_end"] + pd.Timedelta(days=1),
                q3["period_end"],
            ),

            "Q4": (
                q3["period_end"] + pd.Timedelta(days=1),
                annual_row["period_end"],
            ),
        }

        source_rows = {
            "Q1": q1,
            "Q2": q2,
            "Q3": q3,
            "Q4": annual_row,
        }

        # ----------------------------------------------
        # Create normalized quarterly records
        # ----------------------------------------------

        for quarter, value in standalone_values.items():

            source = source_rows[quarter]

            quarter_start, quarter_end = standalone_dates[quarter]

            quarterly_records.append({

                "company": annual_row["company"],

                "metric": "revenue",

                "fiscal_year_end": fiscal_end,

                "fiscal_period": quarter,

                "period_start": quarter_start,

                "period_end": quarter_end,

                "value": value,

                "unit": annual_row["unit"],

                "source_filed_date": source["filed_date"],

                "source_accession_number": source["accession_number"],

                "calculation": (
                    "reported"
                    if quarter == "Q1"
                    else "derived_from_cumulative_or_annual"
                ),

            })

    return pd.DataFrame(quarterly_records)


# ==================================================
# 6. RECONCILE ANNUAL AND QUARTERLY REVENUE
# ==================================================

def reconcile_revenue(
    annual: pd.DataFrame,
    quarterly: pd.DataFrame,
) -> None:
    """
    Compare annual revenue against the sum of normalized
    Q1, Q2, Q3 and Q4 revenue.
    """

    print("\nANNUAL VS QUARTERLY RECONCILIATION:")

    if quarterly.empty:

        print("No quarterly observations available for reconciliation.")

        return

    quarterly_totals = (
        quarterly.groupby("fiscal_year_end")["value"]
        .sum()
    )

    for _, row in annual.iterrows():

        year_end = row["period_end"]

        annual_value = row["value"]

        quarterly_value = quarterly_totals.get(year_end)

        if quarterly_value is None:

            print(
                f"{year_end.date()} | "
                "No normalized quarterly data"
            )

            continue

        difference = annual_value - quarterly_value

        status = "PASS" if difference == 0 else "CHECK"

        print(
            f"{year_end.date()} | "
            f"Annual: {annual_value:,.0f} | "
            f"Quarterly sum: {quarterly_value:,.0f} | "
            f"Difference: {difference:,.0f} | "
            f"{status}"
        )


# ==================================================
# 7. MAIN EXECUTION
# ==================================================

def main():

    print("Loading extracted financial observations...")

    df = load_financial_facts(INPUT_FILE)

    print("Total raw observations:", len(df))

    # Select annual and cumulative quarterly observations.
    annual = get_annual_revenue(df)

    cumulative = get_cumulative_quarters(df)

    # Display annual observations.
    print("\nANNUAL PERIODS:")

    print(
        annual[
            ["period_start", "period_end", "value", "filed_date"]
        ].to_string(index=False)
    )

    # Display cumulative quarterly observations.
    print("\nCUMULATIVE QUARTERLY PERIODS:")

    print(
        cumulative[
            [
                "period_start",
                "period_end",
                "fiscal_period",
                "value",
                "filed_date",
            ]
        ]
        .sort_values(["period_end", "fiscal_period"])
        .to_string(index=False)
    )

    print("\nAnnual observations:", len(annual))

    print("Cumulative quarterly observations:", len(cumulative))

    # Build standalone quarterly revenue.
    quarterly = build_quarterly_revenue(
        annual,
        cumulative,
    )

    # Reconcile annual and quarterly revenue.
    reconcile_revenue(
        annual,
        quarterly,
    )

    # ----------------------------------------------
    # Save normalized datasets
    # ----------------------------------------------

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    annual_file = OUTPUT_DIR / "nike_annual_revenue.csv"

    quarterly_file = OUTPUT_DIR / "nike_quarterly_revenue.csv"

    annual.to_csv(
        annual_file,
        index=False,
    )

    quarterly.to_csv(
        quarterly_file,
        index=False,
    )

    # ----------------------------------------------
    # Display final results
    # ----------------------------------------------

    print("\nNORMALIZATION COMPLETE")

    print("Annual revenue saved:", annual_file)

    print("Quarterly revenue saved:", quarterly_file)

    print("\nQUARTERLY REVENUE PREVIEW:")

    if not quarterly.empty:

        print(
            quarterly[
                [
                    "fiscal_year_end",
                    "fiscal_period",
                    "period_start",
                    "period_end",
                    "value",
                ]
            ]
            .tail(12)
            .to_string(index=False)
        )


if __name__ == "__main__":
    main()
