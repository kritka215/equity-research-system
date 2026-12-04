"""Research summary JSON and strategy comparison reporting for Phase 9."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


def build_research_summary(
    universe_tickers: list[str],
    efficiency_df: pd.DataFrame,
    factor_summary_df: pd.DataFrame,
    signal_val_df: pd.DataFrame,
    strategy_comp_df: pd.DataFrame,
    out_dir: str | Path,
) -> dict[str, Any]:
    """Write structured research_summary.json separating tested vs significant vs robust strategies."""
    eff_sig = int((efficiency_df["interpretation"] == "statistically_significant_dependence").sum()) if not efficiency_df.empty else 0
    vol_sig = int((efficiency_df["interpretation"] == "significant_volatility_clustering").sum()) if not efficiency_df.empty else 0

    summary = {
        "universe_count": len(universe_tickers),
        "universe_disclosure": "Conditional on 2026 surviving large-cap US equities; survivorship bias NOT eliminated.",
        "execution_assumptions": {
            "fundamental_availability": "filing_date + 1 trading day",
            "execution_lag": "next eligible trading session (t + 1)",
            "base_one_way_cost_bps": 10.0,
            "cost_note": "Parameterized estimate, not observed exchange spreads.",
        },
        "market_efficiency": {
            "total_tests": int(len(efficiency_df)),
            "significant_return_dependence_bh_fdr": eff_sig,
            "significant_volatility_clustering_bh_fdr": vol_sig,
        },
        "factors_tested": int(len(factor_summary_df)),
        "signals_tested": int(len(signal_val_df)),
        "strategy_classifications": (
            strategy_comp_df["classification"].value_counts().to_dict()
            if not strategy_comp_df.empty and "classification" in strategy_comp_df.columns
            else {}
        ),
        "caveats": [
            "N=37 small cross-section; tercile sorting used instead of 10 deciles.",
            "Phase 8 NLP signals limited to 12 companies (2023-2026); FinBERT unavailable; human labels pending.",
            "Long-short strategies are hypothetical due to unavailable historical short-borrow fees.",
        ],
    }
    Path(out_dir, "research_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary
