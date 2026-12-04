
from pathlib import Path
import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parents[2]

INPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_all_financial_facts.csv"
)

OUTPUT_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "fy2017_cashflow_basis_inputs.csv"
)


def main():
    data = pd.read_csv(INPUT_PATH)

    required = {
        "metric",
        "period_start",
        "period_end",
        "filed_date",
        "accession_number",
        "value",
    }

    missing = required - set(data.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {sorted(missing)}"
        )

    data["period_start"] = pd.to_datetime(
        data["period_start"], errors="coerce"
    )
    data["period_end"] = pd.to_datetime(
        data["period_end"], errors="coerce"
    )
    data["filed_date"] = pd.to_datetime(
        data["filed_date"], errors="coerce"
    )

    cfo = data[
        data["metric"].astype(str).str.lower()
        == "operating_cash_flow"
    ].copy()

    # FY2017 runs from June 1, 2016 to May 31, 2017.
    # Include later comparative filings through July 2018.
    cfo = cfo[
        cfo["period_end"].between(
            "2016-05-31", "2017-05-31"
        )
        & cfo["filed_date"].between(
            "2016-01-01", "2018-12-31"
        )
    ].copy()

    columns = [
        column for column in [
            "ticker",
            "metric",
            "period_start",
            "period_end",
            "value",
            "unit",
            "form",
            "filed_date",
            "accession_number",
            "xbrl_tag",
        ]
        if column in cfo.columns
    ]

    cfo = cfo.sort_values(
        ["period_end", "period_start", "filed_date"]
    )

    cfo[columns].to_csv(
        OUTPUT_PATH,
        index=False
    )

    print(f"Matching source observations: {len(cfo)}")
    print(f"Saved: {OUTPUT_PATH}")

    print("\nFY2017 cash-flow source history:")
    print(
        cfo[columns].to_string(index=False)
    )


if __name__ == "__main__":
    main()
