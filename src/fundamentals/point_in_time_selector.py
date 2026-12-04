
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parents[2]

HISTORY_FILE = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "nike_normalized_observation_history.csv"
)


def load_history(path=HISTORY_FILE):
    if not path.exists():
        raise FileNotFoundError(
            f"Observation history not found: {path}"
        )

    data = pd.read_csv(path)

    for column in [
        "available_date",
        "filed_date",
        "period_start",
        "period_end",
    ]:
        data[column] = pd.to_datetime(
            data[column],
            errors="coerce",
        )

    return data


def get_period_history(
    data,
    metric,
    period_start,
    period_end,
    ticker="NKE",
    unit=None,
):
    """Return all filing observations for one economic period."""

    start = pd.Timestamp(period_start)
    end = pd.Timestamp(period_end)

    selected = data[
        (data["ticker"] == ticker)
        & (data["metric"] == metric)
        & (data["period_start"] == start)
        & (data["period_end"] == end)
    ].copy()

    if unit is not None:
        selected = selected[selected["unit"] == unit]

    return selected.sort_values(
        ["available_date", "accession_number"]
    )


def select_as_of(
    data,
    metric,
    period_start,
    period_end,
    as_of_date,
    ticker="NKE",
    unit=None,
):
    """
    Select the latest observation available on or before
    the requested historical date.
    """

    as_of_date = pd.Timestamp(as_of_date)

    history = get_period_history(
        data=data,
        metric=metric,
        period_start=period_start,
        period_end=period_end,
        ticker=ticker,
        unit=unit,
    )

    eligible = history[
        history["available_date"] <= as_of_date
    ]

    if eligible.empty:
        return None

    latest = eligible.sort_values(
        ["available_date", "filed_date", "accession_number"]
    )

    return latest.iloc[-1]


def select_original(
    data,
    metric,
    period_start,
    period_end,
    ticker="NKE",
    unit=None,
):
    """Select the earliest available observation for a period."""

    history = get_period_history(
        data=data,
        metric=metric,
        period_start=period_start,
        period_end=period_end,
        ticker=ticker,
        unit=unit,
    )

    if history.empty:
        return None

    return history.iloc[0]


def select_latest(
    data,
    metric,
    period_start,
    period_end,
    ticker="NKE",
    unit=None,
):
    """Select the latest currently available observation."""

    history = get_period_history(
        data=data,
        metric=metric,
        period_start=period_start,
        period_end=period_end,
        ticker=ticker,
        unit=unit,
    )

    if history.empty:
        return None

    return history.iloc[-1]


def print_observation(observation, label):
    print(f"\n{label}")
    print("-" * len(label))

    if observation is None:
        print("No matching observation found.")
        return

    print("Metric:", observation["metric"])
    print("Period:", observation["period_start"], "to", observation["period_end"])
    print("Filing fiscal year:", observation["fiscal_year"])
    print("Fiscal period:", observation["fiscal_period"])
    print("Value:", observation["value"])
    print("Unit:", observation["unit"])
    print("Filed date:", observation["filed_date"])
    print("Available date:", observation["available_date"])
    print("Form:", observation["form"])
    print("Accession:", observation["accession_number"])
    print("XBRL tag:", observation["xbrl_tag"])


def main():
    data = load_history()

    metric = "operating_cash_flow"
    period_start = "2015-06-01"
    period_end = "2016-05-31"

    print("POINT-IN-TIME SELECTOR TEST")
    print("===========================")

    history = get_period_history(
        data,
        metric,
        period_start,
        period_end,
    )

    print("\nCOMPLETE OBSERVATION HISTORY")
    print(
        history[
            [
                "value",
                "fiscal_year",
                "filed_date",
                "accession_number",
            ]
        ].to_string(index=False)
    )

    original = select_original(
        data,
        metric,
        period_start,
        period_end,
    )

    print_observation(
        original,
        "ORIGINAL OBSERVATION",
    )

    latest = select_latest(
        data,
        metric,
        period_start,
        period_end,
    )

    print_observation(
        latest,
        "LATEST AVAILABLE OBSERVATION",
    )

    print("\nHISTORICAL AS-OF TESTS")

    for date in [
        "2016-07-22",
        "2018-07-24",
        "2018-07-25",
        "2026-11-21",
    ]:
        observation = select_as_of(
            data,
            metric,
            period_start,
            period_end,
            date,
        )

        print_observation(
            observation,
            f"AS OF {date}",
        )


if __name__ == "__main__":
    main()
