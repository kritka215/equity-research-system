"""
PEER BENCHMARKING ENGINE (company-agnostic).

Operates strictly on the Stage 2 normalized_peer_financials schema.
Preserves reported vs derived vs adjusted vs unavailable figures,
never converts missing/unavailable tags into zero, and explicitly handles
IFRS 16 vs US GAAP ASC 842 lease-accounting comparability.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REQUIRED_NORM_COLS = {
    "ticker", "peer_group", "fiscal_year", "period_end", "accounting_basis",
    "lease_treatment", "comparability_flag", "local_currency", "metric_name",
    "value_local_m", "value_usd_m", "value_status",
}


def validate_normalized_peers(df: pd.DataFrame) -> None:
    missing = REQUIRED_NORM_COLS - set(df.columns)
    if missing:
        raise ValueError(f"Normalized peer DataFrame missing required columns: {sorted(missing)}")


def select_peers(
    norm_df: pd.DataFrame,
    subject_ticker: str,
    peer_groups: list[str] | None = None,
    include_subject: bool = False,
) -> pd.DataFrame:
    """
    Filter normalized dataset to configured peer groups.
    Guarantees the subject company is never accidentally included as a peer
    unless include_subject=True.
    """
    validate_normalized_peers(norm_df)
    d = norm_df.copy()
    if not include_subject:
        d = d[d["ticker"] != subject_ticker]
    if peer_groups is not None:
        d = d[d["peer_group"].isin(peer_groups)]
    return d


def compute_peer_metrics(norm_df: pd.DataFrame) -> pd.DataFrame:
    """
    Compute standardized financial & operating benchmarking metrics per
    (ticker, fiscal_year), preserving reported values and separating any
    IFRS-16-to-US-GAAP lease adjustments.
    """
    validate_normalized_peers(norm_df)
    meta_cols = [
        "ticker", "peer_group", "fiscal_year", "period_start", "period_end",
        "accounting_basis", "lease_treatment", "comparability_flag", "local_currency",
    ]
    meta_cols = [c for c in meta_cols if c in norm_df.columns]
    meta_df = norm_df[meta_cols].drop_duplicates(subset=["ticker", "fiscal_year"])

    # Only use non-unavailable numeric USD values; unavailable stays NaN
    valid = norm_df[norm_df["value_status"] != "unavailable"].copy()
    wide = valid.pivot_table(
        index=["ticker", "fiscal_year"],
        columns="metric_name",
        values="value_usd_m",
        aggfunc="first",
    ).reset_index()

    df = meta_df.merge(wide, on=["ticker", "fiscal_year"], how="left")
    df = df.sort_values(["ticker", "fiscal_year"]).reset_index(drop=True)

    def _col(name: str) -> pd.Series:
        return df[name] if name in df.columns else pd.Series(np.nan, index=df.index, dtype=float)

    rev = _col("revenue")
    cogs = _col("cost_of_revenue")
    gp = _col("gross_profit")
    ebit = _col("operating_income")
    sga = _col("sga")
    da = _col("da")
    ni = _col("net_income")
    inv = _col("inventory")
    ar = _col("receivables")
    ap = _col("accounts_payable")

    df["revenue_usd_m"] = rev
    df["revenue_growth"] = df.groupby("ticker")["revenue_usd_m"].pct_change(fill_method=None)
    df["gross_margin"] = gp / rev.where(rev > 0)
    df["ebit_margin_reported"] = ebit / rev.where(rev > 0)
    df["sga_pct_rev"] = sga / rev.where(rev > 0)
    df["net_margin"] = ni / rev.where(rev > 0)
    df["da_pct_rev"] = da / rev.where(rev > 0)

    df["ebitda_reported_usd_m"] = ebit + da
    df["ebitda_margin_reported"] = df["ebitda_reported_usd_m"] / rev.where(rev > 0)

    # Working capital efficiency
    df["dio_days"] = (inv / cogs.where(cogs > 0)) * 365.0
    df["dso_days"] = (ar / rev.where(rev > 0)) * 365.0
    df["dpo_days"] = (ap / cogs.where(cogs > 0)) * 365.0
    df["ccc_days"] = df["dso_days"] + df["dio_days"] - df["dpo_days"]

    # Explicit IFRS 16 vs US GAAP ASC 842 lease-adjusted EBITDA (never overwrites reported)
    lease_pmt = _col("lease_payments")
    lease_int = _col("lease_interest")
    ebitda_adj = pd.Series(np.nan, index=df.index, dtype=float)
    ebit_adj = pd.Series(np.nan, index=df.index, dtype=float)
    adj_status = []

    for i, r in df.iterrows():
        basis = str(r.get("accounting_basis", ""))
        if basis == "US_GAAP_ASC842":
            ebitda_adj.iloc[i] = df.at[i, "ebitda_reported_usd_m"]
            ebit_adj.iloc[i] = ebit.iloc[i]
            adj_status.append("US_GAAP_Native (Rent already in EBIT/EBITDA)")
        elif basis == "IFRS_16":
            lp = lease_pmt.iloc[i]
            li = lease_int.iloc[i]
            if pd.notna(lp) and pd.notna(df.at[i, "ebitda_reported_usd_m"]):
                # Lease-adjusted proxy: deducts cash lease payments (principal + interest);
                # not a definitive US-GAAP equivalent due to ROU depreciation vs rent timing differences.
                ebitda_adj.iloc[i] = df.at[i, "ebitda_reported_usd_m"] - lp
                ebit_adj.iloc[i] = (ebit.iloc[i] - li) if pd.notna(li) else np.nan
                adj_status.append("IFRS_16_Lease_Adjusted_Proxy (EBITDA - lease_payments; not a definitive US-GAAP equivalent)")
            else:
                adj_status.append("Not_Comparable (IFRS_16 lease cash outflow unavailable)")
        else:
            adj_status.append("Unknown_Basis")

    df["ebitda_lease_adjusted_proxy_usd_m"] = ebitda_adj
    df["ebitda_margin_lease_adjusted_proxy"] = ebitda_adj / rev.where(rev > 0)
    df["ebit_lease_adjusted_proxy_usd_m"] = ebit_adj
    df["lease_adjustment_status"] = adj_status
    return df


def summarize_peer_groups(
    bench_df: pd.DataFrame,
    subject_ticker: str,
    fiscal_year: int | None = None,
) -> pd.DataFrame:
    """
    Summarize median and quartile operating metrics by peer_group,
    strictly excluding subject_ticker from peer group medians.
    """
    peers_only = bench_df[bench_df["ticker"] != subject_ticker].copy()
    if fiscal_year is not None:
        peers_only = peers_only[peers_only["fiscal_year"] == fiscal_year]
    metrics = ["revenue_growth", "gross_margin", "ebit_margin_reported", "ebitda_margin_reported", "ebitda_margin_lease_adjusted_proxy", "dio_days"]
    rows = []
    for grp, gdf in peers_only.groupby("peer_group"):
        for m in metrics:
            s = gdf[m].dropna()
            if s.empty:
                continue
            rows.append({
                "peer_group": grp,
                "metric": m,
                "n_obs": int(len(s)),
                "median": float(s.median()),
                "q1": float(s.quantile(0.25)),
                "q3": float(s.quantile(0.75)),
            })
    return pd.DataFrame(rows)
