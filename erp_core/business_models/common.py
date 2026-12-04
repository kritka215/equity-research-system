"""
Common abstractions and provenance helpers for business-model-specific engines.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any
import numpy as np
import pandas as pd


@dataclass(frozen=True)
class BusinessModelSpec:
    """Metadata describing a supported business-model archetype."""

    name: str
    key_revenue_drivers: tuple[str, ...]
    key_cost_drivers: tuple[str, ...]
    key_reinvestment_drivers: tuple[str, ...]
    primary_valuation_method: str
    notes: str = ""


BUSINESS_MODEL_REGISTRY: dict[str, BusinessModelSpec] = {
    "apparel_footwear": BusinessModelSpec(
        name="Branded Apparel & Footwear",
        key_revenue_drivers=("dtc_vs_wholesale_mix", "geography_growth", "pricing_mix"),
        key_cost_drivers=("gross_margin", "demand_creation_sga", "tariff_cogs_exposure"),
        key_reinvestment_drivers=("inventory_dio", "ppe_capex", "retail_lease_obligations"),
        primary_valuation_method="FCFF DCF (Gordon Growth + Value Driver)",
        notes="Baseline Phases 1-5 archetype.",
    ),
    "technology_software": BusinessModelSpec(
        name="Technology & Enterprise Software / Cloud",
        key_revenue_drivers=("cloud_segment_growth", "rpo_coverage", "deferred_revenue_flow"),
        key_cost_drivers=("gross_margin", "rd_intensity", "sales_marketing_intensity", "sbc_pct_revenue"),
        key_reinvestment_drivers=("datacenter_capex", "working_capital_deferred_rev", "rd_optional_cap"),
        primary_valuation_method="FCFF DCF + SBC-Adjusted FCF & Optional R&D Capitalization Bridge",
        notes="Tracks SBC dilution separately; does not silently capitalize R&D in GAAP base.",
    ),
    "consumer_staples_fmcg": BusinessModelSpec(
        name="Consumer Staples & FMCG",
        key_revenue_drivers=("volume_growth", "price_growth", "mix_growth", "segment_growth"),
        key_cost_drivers=("raw_material_cogs", "advertising_promotion_pct", "employee_cost_pct"),
        key_reinvestment_drivers=("lean_working_capital_ccc", "maintenance_capex", "dividend_payout"),
        primary_valuation_method="FCFF DCF + Input-Cost Margin Sensitivity",
        notes="Separates disclosed VPM from unavailable/analyst assumptions; never fabricates VPM.",
    ),
}


def get_business_model(key: str) -> BusinessModelSpec:
    if key not in BUSINESS_MODEL_REGISTRY:
        raise KeyError(f"Unknown business model '{key}'. Registered: {list(BUSINESS_MODEL_REGISTRY)}")
    return BUSINESS_MODEL_REGISTRY[key]


def record_metric(
    fiscal_year: int,
    metric: str,
    value: Any,
    unit: str,
    status: str,
    source_note: str,
) -> dict[str, Any]:
    """Create a provenance-tagged metric row (never converts missing to zero)."""
    is_missing = value is None or (isinstance(value, float) and np.isnan(value))
    return {
        "fiscal_year": int(fiscal_year),
        "metric": metric,
        "value": np.nan if is_missing else value,
        "unit": unit,
        "value_status": "unavailable" if is_missing else status,
        "source_note": source_note,
    }


YF_PEER_LINE_MAP: dict[str, tuple[str, list[str]]] = {
    "revenue": ("inc", ["Total Revenue", "Operating Revenue"]),
    "cost_of_revenue": ("inc", ["Cost Of Revenue", "Reconciled Cost Of Revenue"]),
    "gross_profit": ("inc", ["Gross Profit"]),
    "sga": ("inc", ["Selling General And Administration"]),
    "operating_income": ("inc", ["Operating Income", "EBIT"]),
    "net_income": ("inc", ["Net Income"]),
    "da": ("cf", ["Depreciation And Amortization", "Reconciled Depreciation"]),
    "inventory": ("bs", ["Inventory"]),
    "receivables": ("bs", ["Accounts Receivable"]),
    "accounts_payable": ("bs", ["Accounts Payable"]),
}


FLOW_PEER_METRICS = {
    "revenue", "cost_of_revenue", "gross_profit", "sga", "operating_income", "net_income", "da",
}


def build_peer_long_rows_from_yf(
    ticker: str,
    company_name: str,
    peer_group: str,
    accounting_basis: str,
    lease_treatment: str,
    comparability_flag: str,
    local_currency: str,
    inc: pd.DataFrame,
    bs: pd.DataFrame,
    cf: pd.DataFrame,
    fx_to_usd: float = 1.0,
    fx_by_fy: dict[int, tuple[float, float]] | None = None,
    max_years: int = 2,
) -> list[dict[str, Any]]:
    """
    Convert raw yfinance IS/BS/CF DataFrames into the long normalized schema
    required by erp_core.peer_benchmarking.validate_normalized_peers.

    When fx_by_fy ({fy: (avg_fx_to_usd, end_fx_to_usd)}) is provided, annual
    flow metrics use fiscal-year average FX and balance-sheet stocks use
    period-end FX.
    """
    srcs = {"inc": inc, "bs": bs, "cf": cf}
    rows: list[dict[str, Any]] = []
    cols = list(inc.columns)[:max_years]
    for col in cols:
        pend = str(col)[:10]
        fy = int(pend[:4])
        for metric_name, (src_key, keys) in YF_PEER_LINE_MAP.items():
            df_src = srcs[src_key]
            val_local = np.nan
            status = "unavailable"
            match_col = col if col in df_src.columns else next(
                (c for c in df_src.columns if str(c)[:4] == str(fy)), None
            )
            if match_col is not None:
                for k in keys:
                    if k in df_src.index and pd.notna(df_src.loc[k, match_col]):
                        val_local = float(df_src.loc[k, match_col]) / 1e6
                        status = "reported"
                        break
            is_flow = metric_name in FLOW_PEER_METRICS
            if fx_by_fy and fy in fx_by_fy:
                fx_rate = fx_by_fy[fy][0] if is_flow else fx_by_fy[fy][1]
                fx_basis = "fy_annual_avg" if is_flow else "period_end"
            else:
                fx_rate = fx_to_usd
                fx_basis = "constant_or_usd"
            val_usd = val_local * fx_rate if pd.notna(val_local) else np.nan
            rows.append({
                "ticker": ticker,
                "company_name": company_name,
                "peer_group": peer_group,
                "fiscal_year": fy,
                "period_end": pend,
                "accounting_basis": accounting_basis,
                "lease_treatment": lease_treatment,
                "comparability_flag": comparability_flag,
                "local_currency": local_currency,
                "metric_name": metric_name,
                "value_local_m": round(val_local, 2) if pd.notna(val_local) else np.nan,
                "value_usd_m": round(val_usd, 2) if pd.notna(val_usd) else np.nan,
                "fx_rate_to_usd": round(fx_rate, 6),
                "fx_basis": fx_basis,
                "value_status": status,
                "source_url": f"https://finance.yahoo.com/quote/{ticker}/financials",
            })
    return rows
