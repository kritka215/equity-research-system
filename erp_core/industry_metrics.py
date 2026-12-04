"""
INDUSTRY METRICS ENGINE (company-agnostic).

Provides:
- Tracked-universe revenue share & universe-qualified HHI (never mislabeled as
  total industry market share when private/regional competitors are excluded).
- Independent 3-dimension segment reconciliation (Product / Geography / Channel).
- Tariff schedule validation & hypothetical COGS/gross-margin sensitivity
  strictly separated from disclosed manufacturing unit-share concentrations.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

REQUIRED_TARIFF_COLS = {
    "hs_code", "product_category", "origin_country", "destination_market",
    "tariff_rate", "rate_type", "effective_date", "official_source_url", "disclosure_status",
}


def compute_tracked_universe_share(
    rev_df: pd.DataFrame,
    universe_coverage: str = "partial_public_peers",
    external_tam_usd_m: float | None = None,
) -> tuple[pd.DataFrame, dict]:
    """
    Compute revenue share within a tracked public-peer universe and universe HHI.
    Expects columns ['ticker', 'revenue_usd_m'] (single fiscal year slice).
    Raises ValueError if external_tam_usd_m is smaller than the tracked universe sum
    or if revenues contain non-positive denominators.
    """
    d = rev_df.dropna(subset=["revenue_usd_m"]).copy()
    if d.empty or (d["revenue_usd_m"] <= 0).any():
        raise ValueError("Tracked universe revenues must be non-empty and strictly positive.")

    tracked_total = float(d["revenue_usd_m"].sum())
    d["tracked_universe_share"] = d["revenue_usd_m"] / tracked_total
    d["share_basis"] = (
        "Comprehensive Industry Universe"
        if universe_coverage == "comprehensive"
        else "Selected Public-Company Sample Share ONLY (NOT industry market share; mixes direct, specialist, and adjacent peers)"
    )

    hhi_val = float(((d["tracked_universe_share"] * 100.0) ** 2).sum())
    hhi_label = "industry_hhi" if universe_coverage == "comprehensive" else "tracked_universe_hhi"

    if external_tam_usd_m is not None:
        if external_tam_usd_m < tracked_total:
            raise ValueError(
                f"Invalid denominator: external TAM ({external_tam_usd_m:,.1f}) < "
                f"tracked universe sum ({tracked_total:,.1f})."
            )
        d["third_party_tam_share"] = d["revenue_usd_m"] / float(external_tam_usd_m)
        d["tam_share_status"] = "THIRD_PARTY_ESTIMATE"
    else:
        d["third_party_tam_share"] = np.nan
        d["tam_share_status"] = "UNAVAILABLE (No free verifiable global TAM)"

    summary = {
        "tracked_universe_total_usd_m": tracked_total,
        "n_companies": int(len(d)),
        "universe_coverage": universe_coverage,
        "hhi_metric_name": hhi_label,
        "hhi_value": round(hhi_val, 1),
    }
    return d.sort_values("tracked_universe_share", ascending=False).reset_index(drop=True), summary


def compute_group_universe_share(
    rev_df: pd.DataFrame,
    group_col: str = "peer_group",
) -> pd.DataFrame:
    """
    Compute revenue shares and sample HHI separately within homogeneous peer groups
    (e.g. direct_global, specialist_premium, adjacent_outdoor).
    Never implies total-industry market share.
    """
    d = rev_df.dropna(subset=["revenue_usd_m", group_col]).copy()
    rows = []
    for grp, gdf in d.groupby(group_col):
        tot = float(gdf["revenue_usd_m"].sum())
        if tot <= 0:
            continue
        shares = gdf["revenue_usd_m"] / tot
        hhi = float(((shares * 100.0) ** 2).sum())
        for (_, r), sh in zip(gdf.iterrows(), shares):
            rows.append({
                "peer_group": grp,
                "ticker": r["ticker"],
                "revenue_usd_m": float(r["revenue_usd_m"]),
                "group_sample_total_usd_m": tot,
                "group_sample_share": float(sh),
                "group_sample_hhi": round(hhi, 1),
                "share_basis": f"Homogeneous Group Sample ({grp}) ONLY — NOT industry market share",
            })
    return pd.DataFrame(rows)


def reconcile_segments_by_dimension(
    seg_df: pd.DataFrame,
    consolidated_rev_by_fy: dict[int, float],
) -> pd.DataFrame:
    """
    Reconcile each segment reporting dimension (Product, Geography, Channel)
    INDEPENDENTLY against consolidated revenue. Never sums across dimensions.
    Preserves unreconciled differences neutrally without inventing attributions.
    """
    rows = []
    for (dim, fy), grp in seg_df.groupby(["dimension", "fiscal_year"]):
        has_unavail = bool((grp["data_status"] == "unavailable").any())
        dim_sum = float(grp["revenue_usd_m"].sum()) if not has_unavail else np.nan
        cons_rev = consolidated_rev_by_fy.get(int(fy), np.nan)
        diff = float(cons_rev - dim_sum) if (pd.notna(cons_rev) and pd.notna(dim_sum)) else np.nan
        statuses = sorted(grp["data_status"].dropna().unique().tolist())
        rec_status = (
            "incomplete_dimension_disclosures" if has_unavail
            else ("reconciled" if pd.notna(diff) and abs(diff) < 1.0 else "unreconciled_difference")
        )
        rows.append({
            "dimension": dim,
            "fiscal_year": int(fy),
            "n_segments": int(len(grp)),
            "dimension_sum_usd_m": round(dim_sum, 2) if pd.notna(dim_sum) else np.nan,
            "consolidated_revenue_usd_m": round(float(cons_rev), 2) if pd.notna(cons_rev) else np.nan,
            "reconciliation_diff_usd_m": round(diff, 2) if pd.notna(diff) else np.nan,
            "reconciliation_status": rec_status,
            "data_statuses_present": ",".join(statuses),
        })
    return pd.DataFrame(rows).sort_values(["dimension", "fiscal_year"]).reset_index(drop=True)


def validate_tariff_schedule(tariff_df: pd.DataFrame) -> None:
    """Ensure every tariff schedule entry has verified classification, effective date, and official URL."""
    missing_cols = REQUIRED_TARIFF_COLS - set(tariff_df.columns)
    if missing_cols:
        raise ValueError(f"Tariff schedule missing required columns: {sorted(missing_cols)}")
    for col in ("hs_code", "origin_country", "destination_market", "effective_date", "official_source_url"):
        if tariff_df[col].isna().any() or (tariff_df[col].astype(str).str.strip() == "").any():
            raise ValueError(f"Tariff schedule contains empty/null values in required provenance column '{col}'.")


def model_tariff_margin_sensitivity(
    tariff_df: pd.DataFrame,
    sourcing_df: pd.DataFrame,
    revenue_usd_m: float,
    cogs_usd_m: float,
    us_revenue_share: float | None,
    customs_value_to_cogs: float | None,
    incremental_rate_shock: float,
    origin_country: str = "Vietnam",
    product_category: str = "Footwear",
) -> dict:
    """
    Compute a strictly labelled HYPOTHETICAL gross-margin sensitivity for an incremental
    tariff shock on a sourcing origin, separating disclosed unit-sourcing share from
    unreported customs-value/US-import assumptions.
    Returns status='UNAVAILABLE' if required exposure assumptions are not supplied.
    """
    validate_tariff_schedule(tariff_df)
    src_match = sourcing_df[
        (sourcing_df["origin_country"] == origin_country)
        & (sourcing_df["product_category"] == product_category)
    ]
    unit_share = float(src_match["share_of_units_pct"].iloc[0]) if not src_match.empty else np.nan

    if us_revenue_share is None or customs_value_to_cogs is None or pd.isna(unit_share):
        return {
            "origin_country": origin_country,
            "product_category": product_category,
            "disclosed_unit_share": unit_share,
            "incremental_rate_shock": incremental_rate_shock,
            "estimated_tariff_cost_usd_m": np.nan,
            "gross_margin_impact_bps": np.nan,
            "status": "UNAVAILABLE (Missing US import share or FOB customs-to-COGS ratio)",
        }

    # Hypothetical exposure: COGS * US share * origin unit share * (FOB/COGS) * incremental tariff shock
    est_customs_base = cogs_usd_m * float(us_revenue_share) * unit_share * float(customs_value_to_cogs)
    est_cost = est_customs_base * float(incremental_rate_shock)
    gm_impact_bps = -(est_cost / revenue_usd_m) * 10000.0
    return {
        "origin_country": origin_country,
        "product_category": product_category,
        "disclosed_unit_share": round(unit_share, 4),
        "incremental_rate_shock": round(incremental_rate_shock, 4),
        "estimated_customs_base_usd_m": round(est_customs_base, 1),
        "estimated_tariff_cost_usd_m": round(est_cost, 1),
        "gross_margin_impact_bps": round(gm_impact_bps, 1),
        "status": "MODELLED_SENSITIVITY_NOT_REPORTED_COST",
    }
