"""Stage 10F — Scenario analysis and valuation bridge reusing frozen Phase 1-6 valuation outputs."""

from __future__ import annotations

from typing import Any

import pandas as pd

from erp_core.integrated_research.orchestration import ResearchContext


def _extract_col_like(row: pd.Series, prefixes: tuple[str, ...]) -> float | None:
    for p in prefixes:
        for col in row.index:
            if col.lower().startswith(p) and pd.notna(row[col]):
                try:
                    return float(row[col])
                except (TypeError, ValueError):
                    continue
    return None


def build_scenario_and_valuation_bridge(
    ctx: ResearchContext,
    macro_map: dict[str, Any],
    assumption_df: pd.DataFrame,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Build scenario_analysis.json and valuation_bridge.json from Phase 1-6 outputs."""
    base_val = bull_val = bear_val = None
    mkt_price = ctx.snapshot.get("market_price")

    if not ctx.valuation_summary_df.empty:
        r0 = ctx.valuation_summary_df.iloc[0]
        base_val = _extract_col_like(r0, ("value_per_share",))
        if mkt_price is None:
            mkt_price = _extract_col_like(r0, ("market_price",))
        # Check if multiple scenario rows exist in dcf_summary.csv (e.g. Bear Case row in ADS/HUL)
        if "methodology" in ctx.valuation_summary_df.columns:
            bear_rows = ctx.valuation_summary_df[
                ctx.valuation_summary_df["methodology"].astype(str).str.contains("Bear", case=False, na=False)
            ]
            if not bear_rows.empty:
                bear_val = _extract_col_like(bear_rows.iloc[0], ("value_per_share",))

    if not ctx.scenario_valuation_df.empty:
        scen_col = ctx.scenario_valuation_df.columns[0]
        for _, sr in ctx.scenario_valuation_df.iterrows():
            key = str(sr[scen_col]).lower()
            v = _extract_col_like(sr, ("value_per_share",))
            if "base" in key and v is not None:
                base_val = v
            elif "bull" in key and v is not None:
                bull_val = v
            elif "bear" in key and v is not None:
                bear_val = v

    # Fallback bull/bear sensitivity bounds from sensitivity_df if explicit bull/bear rows absent
    if base_val is not None and (bull_val is None or bear_val is None) and not ctx.sensitivity_df.empty:
        num_df = ctx.sensitivity_df.select_dtypes(include="number")
        if not num_df.empty:
            vals = num_df.to_numpy().flatten()
            vals = vals[pd.notna(vals)]
            if len(vals) > 0:
                if bear_val is None:
                    bear_val = float(min(vals.min(), base_val))
                if bull_val is None:
                    bull_val = float(max(vals.max(), base_val))

    upside = (base_val / mkt_price - 1.0) if (base_val is not None and mkt_price is not None and mkt_price > 0) else None

    # Comps reconciliation
    comps_summary: list[dict[str, Any]] = []
    if not ctx.comps_df.empty:
        mcol = ctx.comps_df.columns[0]
        for _, cr in ctx.comps_df.iterrows():
            comps_summary.append({str(k): cr[k] for k in ctx.comps_df.columns if k != mcol} | {"multiple": str(cr[mcol])})

    scenarios = {
        "ticker": ctx.ticker,
        "currency": ctx.currency,
        "valuation_method": ctx.valuation_method,
        "market_price": mkt_price,
        "scenarios": {
            "base": {
                "label": "Base Case",
                "implied_value_per_share": base_val,
                "source": f"{ctx.slug}/valuation (Phase 1/5/6)",
                "epistemic_label": "MODEL ESTIMATE",
            },
            "bull": {
                "label": "Bull Case",
                "implied_value_per_share": bull_val,
                "source": "Phase 2/5/6 scenario or sensitivity upper bound" if bull_val is not None else "unavailable",
                "epistemic_label": "MODEL ESTIMATE" if bull_val is not None else "MISSING",
            },
            "bear": {
                "label": "Bear Case",
                "implied_value_per_share": bear_val,
                "source": "Phase 2/5/6 scenario or sensitivity lower bound" if bear_val is not None else "unavailable",
                "epistemic_label": "MODEL ESTIMATE" if bear_val is not None else "MISSING",
            },
        },
        "macro_driver_count": macro_map.get("driver_count", 0),
    }

    bridge = {
        "ticker": ctx.ticker,
        "currency": ctx.currency,
        "valuation_method": ctx.valuation_method,
        "market_price": mkt_price,
        "base_implied_value": base_val,
        "bull_implied_value": bull_val,
        "bear_implied_value": bear_val,
        "base_vs_market_upside_pct": upside,
        "comps_reconciliation": comps_summary,
        "reconciliation_note": (
            "DCF / Residual Income and Comparable Multiples are reported separately without mechanical averaging."
        ),
        "bridge_chain": [
            {"stage": "1_Macro_Drivers", "count": macro_map.get("driver_count", 0)},
            {"stage": "2_Operating_Assumptions", "count": int(len(assumption_df))},
            {"stage": "3_Valuation_Model", "method": ctx.valuation_method, "base_value": base_val},
            {"stage": "4_Market_Comparison", "market_price": mkt_price, "implied_upside": upside},
        ],
    }
    return scenarios, bridge


def propagate_macro_shock_to_valuation(
    ctx: ResearchContext,
    bridge: dict[str, Any],
    macro_code: str = "DGS10",
    rate_shock_bps: float = 100.0,
) -> dict[str, Any]:
    """Quantitatively propagate a macro yield shock (+bps -> +WACC/Ke) using sensitivity or Gordon duration."""
    base_val = bridge.get("base_implied_value")
    if base_val is None or ctx.valuation_summary_df.empty:
        return {"macro_code": macro_code, "shock_bps": rate_shock_bps, "shocked_value": None, "delta_pct": None}

    r0 = ctx.valuation_summary_df.iloc[0]
    wacc = _extract_col_like(r0, ("wacc", "cost_of_equity", "discount_rate"))
    g = _extract_col_like(r0, ("terminal_g", "terminal_growth")) or 0.025
    if wacc is None or wacc <= g + 0.005:
        return {"macro_code": macro_code, "shock_bps": rate_shock_bps, "shocked_value": None, "delta_pct": None}

    shock_dec = rate_shock_bps / 10_000.0
    new_wacc = max(wacc + shock_dec, g + 0.005)
    # Gordon Growth perpetuity duration approximation anchored to upstream WACC & terminal_g
    scale = (wacc - g) / (new_wacc - g)
    shocked_val = float(base_val * scale)
    return {
        "macro_code": macro_code,
        "shock_bps": rate_shock_bps,
        "base_discount_rate": wacc,
        "shocked_discount_rate": new_wacc,
        "base_value": base_val,
        "shocked_value": shocked_val,
        "delta_pct": float(shocked_val / base_val - 1.0),
    }
