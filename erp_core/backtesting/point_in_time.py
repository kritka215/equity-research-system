"""Point-in-time information availability engine and anti-look-ahead guards."""

from __future__ import annotations

import pandas as pd

from erp_core.backtesting.calendar import TradingCalendar


class LookAheadLeakageError(ValueError):
    """Raised when a signal, feature, or execution attempts to use future information."""


def assert_no_future_leakage(
    signal_date: str | pd.Timestamp,
    available_date: str | pd.Timestamp,
    execution_date: str | pd.Timestamp | None = None,
    context: str = "",
) -> None:
    """Enforce strict point-in-time invariants: signal >= available and execution > signal."""
    sig_ts = pd.Timestamp(signal_date).normalize()
    avail_ts = pd.Timestamp(available_date).normalize()
    if pd.isna(avail_ts) or sig_ts < avail_ts:
        raise LookAheadLeakageError(
            f"Look-ahead leakage{f' ({context})' if context else ''}: "
            f"signal_date={sig_ts.date()} precedes available_date={avail_ts}."
        )
    if execution_date is not None:
        exec_ts = pd.Timestamp(execution_date).normalize()
        if pd.isna(exec_ts) or exec_ts <= sig_ts:
            raise LookAheadLeakageError(
                f"Execution timing violation{f' ({context})' if context else ''}: "
                f"execution_date={exec_ts.date()} is not strictly after signal_date={sig_ts.date()}."
            )


def build_point_in_time_panel(
    canonical_panel_df: pd.DataFrame,
    forensic_panel_df: pd.DataFrame | None,
    provenance_df: pd.DataFrame | None,
    calendar: TradingCalendar,
    lag_trading_days: int = 1,
) -> pd.DataFrame:
    """Construct point-in-time fundamental/forensic panel indexed by filing_date + lag."""
    if canonical_panel_df.empty:
        return pd.DataFrame()

    df = canonical_panel_df.copy()
    if "filing_date" not in df.columns or df["filing_date"].isna().any():
        raise ValueError("canonical_panel_df must contain non-null filing_date for all rows.")

    # Merge forensic metrics if supplied (preserving exact Phase 7 column names + aliases)
    if forensic_panel_df is not None and not forensic_panel_df.empty:
        forensic_cols = [
            "ticker",
            "fiscal_year",
            "m_score",
            "beneish_flag",
            "beneish_dq",
            "accrual_ratio",
            "cash_conversion",
            "f_score_total",
            "f_score_partial",
            "piotroski_dq",
            "z_score",
            "distress_zone",
            "altman_dq",
            "reality_check_flag_count",
        ]
        keep_f = [c for c in forensic_cols if c in forensic_panel_df.columns]
        f_sub = forensic_panel_df[keep_f].drop_duplicates(subset=["ticker", "fiscal_year"])
        df = df.merge(f_sub, on=["ticker", "fiscal_year"], how="left")

    # Attach earliest SEC accession number per (ticker, fiscal_year) when available
    if provenance_df is not None and not provenance_df.empty and "accession_number" in provenance_df.columns:
        acc = (
            provenance_df.sort_values("filing_date")
            .groupby(["ticker", "fiscal_year"], as_index=False)["accession_number"]
            .first()
        )
        df = df.merge(acc, on=["ticker", "fiscal_year"], how="left")
    elif "accession_number" not in df.columns:
        df["accession_number"] = None

    df["period_end_dt"] = pd.to_datetime(df["period_end"]).dt.normalize()
    df["filing_date_dt"] = pd.to_datetime(df["filing_date"]).dt.normalize()
    df["available_date"] = df["filing_date_dt"].apply(
        lambda d: calendar.next_trading_day(d, steps=lag_trading_days)
    )

    if (df["filing_date_dt"] < df["period_end_dt"]).any():
        bad = df[df["filing_date_dt"] < df["period_end_dt"]][["ticker", "period_end", "filing_date"]]
        raise LookAheadLeakageError(f"Detected filing_date before period_end:\n{bad}")

    return df.sort_values(["ticker", "available_date", "period_end"]).reset_index(drop=True)


def get_as_of_fundamentals(
    pit_panel_df: pd.DataFrame,
    as_of_date: str | pd.Timestamp,
) -> pd.DataFrame:
    """Return latest known observation per ticker strictly available on or before as_of_date."""
    ts = pd.Timestamp(as_of_date).normalize()
    avail = pit_panel_df[pd.to_datetime(pit_panel_df["available_date"]) <= ts]
    if avail.empty:
        return avail.copy()
    return (
        avail.sort_values(["ticker", "available_date", "period_end"])
        .groupby("ticker", as_index=False)
        .last()
    )
