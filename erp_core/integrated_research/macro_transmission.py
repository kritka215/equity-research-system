"""Stage 10B — Macroeconomic transmission framework connecting FRED drivers to company models."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from erp_core.integrated_research.common import load_integrated_config
from erp_core.integrated_research.orchestration import ResearchContext


def _read_latest_fred(prefix: str, macro_dir: Path = Path("data/raw/macro")) -> tuple[float | None, str | None, str | None]:
    if not macro_dir.exists():
        return None, None, None
    cands = sorted(macro_dir.glob(f"{prefix}_*.csv"))
    if not cands:
        return None, None, None
    f = cands[-1]
    df = pd.read_csv(f)
    if df.empty or len(df.columns) < 2:
        return None, None, f.name
    dcol = "observation_date" if "observation_date" in df.columns else df.columns[0]
    vcol = df.columns[1]
    df[vcol] = pd.to_numeric(df[vcol], errors="coerce")
    df = df.dropna(subset=[vcol])
    if df.empty:
        return None, None, f.name
    last = df.iloc[-1]
    return float(last[vcol]), str(last[dcol]), f.name


def build_macro_driver_map(
    ctx: ResearchContext,
    config_path: str | Path = "config/integrated_research.yaml",
) -> dict[str, Any]:
    """Build company-relevant macroeconomic transmission chains."""
    cfg = load_integrated_config(config_path)
    drivers_cfg = cfg.get("macro_drivers", {})
    archetype = ctx.archetype

    chains: list[dict[str, Any]] = []
    for code, spec in drivers_cfg.items():
        applicable = spec.get("applicable_archetypes", [])
        if archetype not in applicable:
            continue
        val, obs_date, src_file = _read_latest_fred(spec.get("fred_prefix", code))
        chains.append(
            {
                "macro_code": code,
                "macro_variable": spec.get("name", code),
                "latest_value": val,
                "unit": spec.get("unit", ""),
                "observation_date": obs_date,
                "source_file": src_file,
                "observation_epistemic_label": "FACT" if val is not None else "MISSING",
                "transmission_mechanism": spec.get("transmission_mechanism", ""),
                "industry_impact": f"Impacts {ctx.snapshot.get('sector', archetype)} demand/cost/discount structure.",
                "company_exposure": f"{ctx.ticker} ({ctx.currency}, {ctx.accounting_standard}) — qualitative exposure assessment.",
                "exposure_epistemic_label": "ANALYST JUDGMENT",
                "operating_driver": spec.get("operating_driver", ""),
                "forecast_input": spec.get("operating_driver", ""),
                "valuation_impact": (
                    "Residual Income cost of equity / NIM"
                    if ctx.valuation_method == "residual_income_banking"
                    else "FCFF and/or WACC discount rate"
                ),
                "direction_rationale": spec.get("direction_note", ""),
            }
        )

    return {
        "ticker": ctx.ticker,
        "archetype": archetype,
        "currency": ctx.currency,
        "driver_count": len(chains),
        "drivers": chains,
    }
