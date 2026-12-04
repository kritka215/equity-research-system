from pathlib import Path

import pandas as pd
import yaml


PROJECT_ROOT = Path(__file__).resolve().parents[2]
BASIS_CONFIG_PATH = (
    PROJECT_ROOT / "config" / "accounting_basis_overrides.yaml"
)


def load_basis_events():
    """Load configured accounting-basis events."""
    if not BASIS_CONFIG_PATH.exists():
        return []

    with open(BASIS_CONFIG_PATH, "r", encoding="utf-8") as file:
        config = yaml.safe_load(file) or {}

    return config.get("events", [])


def select_consistent_basis_observations(data):
    """Select one consistent accounting basis for each configured event.

    The config must specify ``fiscal_year`` at event level and a
    ``period_end`` for each accession override. Accession matching is
    scoped to the event's fiscal year, preventing a comparative FY2016
    observation in a FY2017 filing from being mislabeled as FY2017.

    Before every recast period is available, original-basis observations
    are retained. Once all configured recast periods are present in the
    current snapshot, all recast observations are selected together.
    """
    if data.empty:
        return data.copy()

    required_columns = {
        "ticker", "metric", "period_end", "period_start",
        "filed_date", "accession_number", "value",
    }
    missing = required_columns.difference(data.columns)
    if missing:
        raise ValueError(
            "Accounting-basis selector is missing columns: "
            + ", ".join(sorted(missing))
        )

    result = data.copy()
    result["period_start"] = pd.to_datetime(
        result["period_start"], errors="coerce"
    )
    result["period_end"] = pd.to_datetime(
        result["period_end"], errors="coerce"
    )
    result["filed_date"] = pd.to_datetime(
        result["filed_date"], errors="coerce"
    )
    result["accession_number"] = (
        result["accession_number"].astype(str)
    )

    events = load_basis_events()

    for event in events:
        ticker = str(event["ticker"])
        metric = str(event["metric"])
        fiscal_year = int(event["fiscal_year"])
        overrides = event.get("basis_overrides", [])

        if not overrides:
            continue

        accession_to_basis = {
            str(item["accession_number"]): str(item["basis_id"])
            for item in overrides
        }

        recast_period_ends = {
            pd.Timestamp(item["period_end"])
            for item in overrides
            if str(item["basis_id"]).startswith("recast_")
            and item.get("period_end")
        }
        original_accessions = {
            str(item["accession_number"])
            for item in overrides
            if str(item["basis_id"]) == "original"
        }
        recast_accessions = {
            str(item["accession_number"])
            for item in overrides
            if str(item["basis_id"]).startswith("recast_")
        }

        if not recast_period_ends:
            raise ValueError(
                f"Event {event.get('event_id', metric)} must define "
                "period_end on every recast basis override."
            )

        # Nike's fiscal year ends in May. Derive the fiscal year from
        # the economic period end, not the filing's fiscal year.
        # This is deliberately explicit for the configured NKE event.
        event_mask = (
            (result["ticker"].astype(str) == ticker)
            & (result["metric"].astype(str) == metric)
            & result["accession_number"].isin(
                original_accessions | recast_accessions
            )
            & result["period_end"].notna()
        )

        event_rows = result.loc[event_mask].copy()
        if event_rows.empty:
            continue

        event_rows["_economic_fiscal_year"] = event_rows[
            "period_end"
        ].apply(lambda d: d.year if d.month <= 5 else d.year + 1)
        event_rows = event_rows[
            event_rows["_economic_fiscal_year"] == fiscal_year
        ]

        if event_rows.empty:
            continue

        event_rows["_basis_id"] = event_rows[
            "accession_number"
        ].map(accession_to_basis)

        available_recast_period_ends = set(
            event_rows.loc[
                event_rows["_basis_id"].isin(
                    {accession_to_basis[a] for a in recast_accessions}
                ),
                "period_end",
            ].dropna().tolist()
        )

        recast_complete = recast_period_ends.issubset(
            available_recast_period_ends
        )

        if recast_complete:
            selected_rows = event_rows[
                event_rows["_basis_id"].str.startswith(
                    "recast_", na=False
                )
            ].copy()
            selected_label = "recast"
        else:
            selected_rows = event_rows[
                event_rows["_basis_id"] == "original"
            ].copy()
            selected_label = "original (recast set incomplete)"

        # Do not discard data if a snapshot does not yet contain any
        # observations for the preferred basis.
        if selected_rows.empty:
            continue

        result = result.drop(index=event_rows.index)
        selected_rows = selected_rows.drop(
            columns=["_economic_fiscal_year", "_basis_id"],
            errors="ignore",
        )
        result = pd.concat(
            [result, selected_rows], ignore_index=True
        )

        print(
            f"Accounting basis: {ticker} | {metric} | FY{fiscal_year} "
            f"| {selected_label}"
        )

    return result
