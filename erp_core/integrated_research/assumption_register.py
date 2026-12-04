"""Stage 10C — Assumption register, machine-readable lineage graph, and consistency validation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from erp_core.integrated_research.common import make_stable_id, utc_timestamp
from erp_core.integrated_research.orchestration import ResearchContext


def build_assumption_register(
    ctx: ResearchContext,
    macro_map: dict[str, Any],
) -> tuple[pd.DataFrame, dict[str, Any], dict[str, Any]]:
    """Build structured assumption_register.csv, assumption_lineage.json, and validation checks."""
    now = utc_timestamp()
    rows: list[dict[str, Any]] = []
    edges: list[dict[str, str]] = []

    def _add(
        name: str,
        category: str,
        model_var: str,
        base_v: Any,
        bull_v: Any,
        bear_v: Any,
        unit: str,
        period: str,
        epistemic_cls: str,
        src_ref: str,
        src_date: str,
        hist_ref: str,
        macro_drv: str,
        trans_mech: str,
        exposure: str,
        rationale: str,
        confidence: str,
        val_impact: str,
    ) -> str:
        aid = make_stable_id(ctx.ticker, name, period, prefix="ASM-")
        rows.append(
            {
                "assumption_id": aid,
                "ticker": ctx.ticker,
                "currency": ctx.currency,
                "assumption_name": name,
                "assumption_category": category,
                "model_variable": model_var,
                "base_case_value": base_v,
                "bull_case_value": bull_v,
                "bear_case_value": bear_v,
                "unit": unit,
                "effective_period": period,
                "source_type": epistemic_cls,
                "source_reference": src_ref,
                "source_date": src_date,
                "historical_reference": hist_ref,
                "macro_driver": macro_drv,
                "transmission_mechanism": trans_mech,
                "company_exposure": exposure,
                "rationale": rationale,
                "confidence_level": confidence,
                "validation_status": "validated" if src_ref else "missing_source",
                "valuation_impact": val_impact,
                "created_at": now,
                "updated_at": now,
            }
        )
        if macro_drv:
            edges.append({"from": macro_drv, "to": aid, "relation": "macro_to_assumption"})
        edges.append({"from": aid, "to": model_var, "relation": "assumption_to_model"})
        edges.append({"from": model_var, "to": val_impact, "relation": "model_to_valuation"})
        return aid

    # 1. Historical Fact anchors from history_df (industrial or banking)
    if not ctx.history_df.empty:
        h = ctx.history_df.iloc[-1]
        fy = str(h.get("fiscal_year", "Latest"))
        fdate = str(h.get("filing_date", h.get("period_end", ctx.valuation_date)))
        rev = h.get("revenue") or h.get("total_revenue") or h.get("net_interest_income")
        rev_label = "Latest Historical Net Interest Income" if ctx.archetype == "banking" else "Latest Historical Revenue"
        hist_src = f"{ctx.slug}/jpm_banking_history.csv" if ctx.archetype == "banking" else f"{ctx.slug}/canonical_annual_history.csv"
        if pd.notna(rev):
            _add(
                rev_label,
                "Historical Baseline",
                "base_net_interest_income" if ctx.archetype == "banking" else "base_revenue",
                float(rev),
                float(rev),
                float(rev),
                f"{ctx.currency}_M",
                f"FY{fy}",
                "FACT",
                hist_src,
                fdate,
                f"FY{fy}",
                "DGS10" if ctx.archetype == "banking" else ("RSAFS" if ctx.archetype == "consumer_retail" else ""),
                "Reported historical top-line / NII baseline",
                "Observed historical baseline",
                "Audited SEC/Exchange filing baseline.",
                "High",
                "Residual Income / Forecast Starting Revenue",
            )
        if ctx.archetype == "banking" and pd.notna(h.get("common_equity")):
            ce = float(h["common_equity"])
            _add(
                "Latest Historical Common Equity",
                "Historical Baseline",
                "bv_0",
                ce,
                ce,
                ce,
                f"{ctx.currency}_M",
                f"FY{fy}",
                "FACT",
                hist_src,
                fdate,
                f"FY{fy}",
                "DGS10",
                "Book value anchor for Residual Income valuation",
                "Observed banking equity capital",
                "Audited SEC 10-K common equity.",
                "High",
                "Residual Income Equity Value",
            )

    # 2. Forecast & Valuation Model Estimates from company_config / forecast_income_df / valuation_summary_df
    fcast_cfg = ctx.company_config.get("forecast", {})
    if fcast_cfg:
        rg = fcast_cfg.get("revenue_growth", {})
        base_rg = rg.get("base", np.nan) if isinstance(rg, dict) else np.nan
        bull_rg = rg.get("bull", np.nan) if isinstance(rg, dict) else np.nan
        bear_rg = rg.get("bear", np.nan) if isinstance(rg, dict) else np.nan
        if pd.isna(base_rg) and "long_run_growth" in fcast_cfg:
            base_rg = float(fcast_cfg["long_run_growth"])
            bull_rg = round(base_rg + 0.015, 4)
            bear_rg = round(max(base_rg - 0.015, 0.0), 4)
        if pd.notna(base_rg):
            _add(
                "Forecast Revenue Growth",
                "Operating Driver",
                "revenue_growth",
                base_rg,
                bull_rg,
                bear_rg,
                "ratio",
                "Forecast Horizon",
                "MODEL ESTIMATE",
                f"config/{ctx.slug.upper()}.yaml",
                ctx.valuation_date,
                "Historical CAGR",
                "RSAFS" if ctx.archetype == "consumer_retail" else "CPIAUCSL",
                "Macro demand and pricing volume transmission",
                f"{ctx.ticker} revenue mix",
                "Scenario growth rates configured from Phase 2/5/6 model.",
                "Medium",
                "Forecast Revenue & FCFF",
            )

    if not ctx.valuation_summary_df.empty:
        vrow = ctx.valuation_summary_df.iloc[0]
        wacc_col = next((c for c in ("wacc", "cost_of_equity", "discount_rate") if c in vrow.index and pd.notna(vrow[c])), None)
        if wacc_col:
            w = float(vrow[wacc_col])
            _add(
                f"Discount Rate ({wacc_col})",
                "Valuation Parameter",
                wacc_col,
                w,
                round(max(w - 0.0075, 0.03), 4),
                round(w + 0.0075, 4),
                "ratio",
                "Valuation Date",
                "MODEL ESTIMATE",
                f"{ctx.slug}/valuation",
                ctx.valuation_date,
                "FRED Risk-Free + Beta",
                "DGS10" if ctx.currency == "USD" else "INDIRLTLT01STM",
                "Sovereign yield shifts cost of capital",
                f"{ctx.ticker} capital structure",
                "Phase 1/5/6 discount rate input.",
                "Medium",
                "DCF / Residual Income Equity Value",
            )

    # 3. Management Guidance assumptions from Phase 8
    if not ctx.nlp_guidance_df.empty:
        q_guid = ctx.nlp_guidance_df[ctx.nlp_guidance_df["guidance_type"].astype(str).str.startswith("quantitative")].head(3)
        for _, g in q_guid.iterrows():
            _add(
                f"Management Guidance: {g['metric']} ({g['target_horizon']})",
                "Management Guidance",
                str(g["metric"]),
                g.get("midpoint_value"),
                g.get("high_value"),
                g.get("low_value"),
                str(g.get("unit", "")),
                str(g.get("target_horizon", "")),
                "MANAGEMENT GUIDANCE",
                f"SEC {g.get('form_type')} ({g.get('accession_number', g.get('doc_id'))})",
                str(g.get("filing_date", "")),
                str(g.get("period_end", "")),
                "",
                "Direct forward-looking statement by management",
                ctx.ticker,
                str(g.get("sentence_text", ""))[:220],
                "Medium",
                "Forecast Sanity Benchmark",
            )

    # 4. Macro Exposure Judgments
    for drv in macro_map.get("drivers", []):
        _add(
            f"Macro Exposure: {drv['macro_variable']}",
            "Macro Transmission",
            drv["operating_driver"],
            drv["latest_value"],
            None,
            None,
            drv["unit"],
            str(drv["observation_date"] or "Latest"),
            "ANALYST JUDGMENT",
            str(drv["source_file"] or "data/raw/macro"),
            str(drv["observation_date"] or ""),
            "FRED historical series",
            drv["macro_code"],
            drv["transmission_mechanism"],
            drv["company_exposure"],
            drv["direction_rationale"],
            "Low-Medium",
            drv["valuation_impact"],
        )

    reg_df = pd.DataFrame(rows)
    lineage = {
        "ticker": ctx.ticker,
        "generated_at_utc": now,
        "node_count": len(rows),
        "edge_count": len(edges),
        "edges": edges,
    }
    validation = validate_assumptions(reg_df, ctx)
    return reg_df, lineage, validation


def validate_assumptions(reg_df: pd.DataFrame, ctx: ResearchContext) -> dict[str, Any]:
    """Validate source lineage, currency consistency, and missingness in assumption register."""
    if reg_df.empty:
        return {"status": "WARN", "issues": ["Assumption register is empty."]}
    issues: list[str] = []
    missing_src = int((reg_df["validation_status"] == "missing_source").sum())
    if missing_src > 0:
        issues.append(f"{missing_src} assumption(s) lack source_reference.")
    bad_ccy = reg_df[reg_df["currency"] != ctx.currency]
    if not bad_ccy.empty:
        issues.append(f"{len(bad_ccy)} assumption(s) have mismatched currency.")
    return {
        "status": "PASS" if not issues else "WARN",
        "total_assumptions": int(len(reg_df)),
        "by_source_type": reg_df["source_type"].value_counts().to_dict(),
        "issues": issues,
    }
