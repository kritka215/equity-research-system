"""Point-in-time validation of management claims with period-comparability and confounding checks."""

from __future__ import annotations

import re
from typing import Any

import numpy as np
import pandas as pd

_QUARTERLY_OR_YTD_RE = re.compile(
    r"\b(?:first|second|third|fourth)\s+quarter\b|\bq[1-4]\b|"
    r"\b(?:three|six|nine)\s+months\b|\bfirst\s+half\b|\bsecond\s+half\b",
    re.IGNORECASE,
)
_FULL_YEAR_RE = re.compile(
    r"\b(?:full\s+year|fiscal\s+(?:year\s+)?20\d{2}|coming\s+years|annual|long[- ]term)\b",
    re.IGNORECASE,
)
_RETROSPECTIVE_RE = re.compile(
    r"\b(?:was\s+primarily\s+driven\s+by|decreased\s+in\s+20\d{2}|increased\s+in\s+20\d{2}|"
    r"we\s+implemented\s+certain)\b",
    re.IGNORECASE,
)
_EXPLICIT_CAPEX_DIR_RE = re.compile(
    r"\b(?:expect|plan|anticipate|project|forecast|will)\b.{0,60}\b(?:capital\s+expenditures?|capex)\b.{0,50}"
    r"\b(?:increase|higher|grow|expand|decrease|lower|moderate|decline|reduce)\b",
    re.IGNORECASE,
)
_CONTINUE_INVEST_CAPEX_RE = re.compile(
    r"\bcontinue\s+to\s+invest\s+in\s+capital\s+expenditures?\b",
    re.IGNORECASE,
)
_RESTRUCTURING_COST_RE = re.compile(
    r"\b(?:incur\s+(?:about|approximately)?\s*\$?\d+|restructuring\s+costs?|acquisition\s+and\s+integration)\b",
    re.IGNORECASE,
)
_CUSTOMER_DISCIPLINE_RE = re.compile(
    r"\b(?:capital\s+discipline\s+by\s+our\s+customers|by\s+our\s+customers)\b",
    re.IGNORECASE,
)
_MARGIN_OR_COST_ACTION_RE = re.compile(
    r"\b(?:reduce\s+(?:our\s+)?(?:cost|costs|operating\s+expenses?|selling\s+and\s+administrative)|"
    r"lower\s+expenses?|cost[- ]reduction|streamline|operating\s+leverage|"
    r"favorable\s+impact\s+on\s+our\s+overall\s+profitability|expand\s+(?:gross|operating)?\s*margins?|"
    r"margin\s+expansion)\b",
    re.IGNORECASE,
)
_VOLATILE_MACRO_RE = re.compile(
    r"\b(?:remain\s+volatile|closely\s+monitor\s+macroeconomic)\b",
    re.IGNORECASE,
)
_INVENTORY_UNRELATED_RE = re.compile(
    r"\b(?:undistributed\s+earnings|fulfillment\s+network\s+to\s+accommodate)\b",
    re.IGNORECASE,
)


def _compute_panel_ratios(panel_df: pd.DataFrame) -> pd.DataFrame:
    df = panel_df.copy()
    df["period_end"] = df["period_end"].astype(str)
    rev = pd.to_numeric(df.get("revenue"), errors="coerce")
    gp = pd.to_numeric(df.get("gross_profit"), errors="coerce")
    oi = pd.to_numeric(df.get("operating_income"), errors="coerce")
    capex = pd.to_numeric(df.get("capex"), errors="coerce").abs()
    inv = pd.to_numeric(df.get("inventory"), errors="coerce")
    cfo = pd.to_numeric(df.get("cfo"), errors="coerce")

    df["gross_margin"] = np.where(rev > 0, gp / rev, np.nan)
    df["operating_margin"] = np.where(rev > 0, oi / rev, np.nan)
    df["capex_intensity"] = np.where(rev > 0, capex / rev, np.nan)
    df["inventory_to_revenue"] = np.where(rev > 0, inv / rev, np.nan)
    df["cfo_margin"] = np.where(rev > 0, cfo / rev, np.nan)
    df["capex_abs"] = capex
    df["revenue_num"] = rev
    return df.sort_values(["ticker", "period_end"]).reset_index(drop=True)


def _infer_horizon_type(form_type: str, claim_text: str) -> str:
    if _QUARTERLY_OR_YTD_RE.search(claim_text):
        return "quarterly_or_ytd"
    if str(form_type).upper().startswith("10-Q") and not _FULL_YEAR_RE.search(claim_text):
        return "quarterly_or_ytd"
    return "annual_or_multiyear"


def validate_claims_against_outcomes(
    claims_df: pd.DataFrame,
    canonical_panel_df: pd.DataFrame,
) -> pd.DataFrame:
    """Link MD&A claims to strictly subsequent annual periods with comparability & confounding guards."""
    if claims_df.empty:
        return pd.DataFrame()

    panel = _compute_panel_ratios(canonical_panel_df)
    by_ticker = {t: grp.reset_index(drop=True) for t, grp in panel.groupby("ticker")}

    results: list[dict[str, Any]] = []
    for _, claim in claims_df.iterrows():
        ticker = claim["ticker"]
        claim_period = str(claim["period_end"])
        form_type = str(claim.get("form_type", "10-K"))
        claim_text = str(claim.get("claim_text", ""))
        horizon_type = _infer_horizon_type(form_type, claim_text)
        t_panel = by_ticker.get(ticker)

        if t_panel is None or t_panel.empty:
            results.append(
                {
                    **claim.to_dict(),
                    "claim_horizon_type": horizon_type,
                    "outcome_frequency": None,
                    "period_comparable": False,
                    "comparability_note": "no_canonical_panel_for_ticker",
                    "base_period_end": None,
                    "outcome_period_end": None,
                    "realized_metric_name": None,
                    "base_value": np.nan,
                    "outcome_value": np.nan,
                    "realized_change": np.nan,
                    "validation_status": "unavailable_realized_metric",
                }
            )
            continue

        prior_or_curr = t_panel[t_panel["period_end"] <= claim_period]
        subsequent = t_panel[t_panel["period_end"] > claim_period]

        if prior_or_curr.empty or subsequent.empty:
            results.append(
                {
                    **claim.to_dict(),
                    "claim_horizon_type": horizon_type,
                    "outcome_frequency": "annual_10k",
                    "period_comparable": False,
                    "comparability_note": "no_subsequent_annual_period_available",
                    "base_period_end": prior_or_curr.iloc[-1]["period_end"] if not prior_or_curr.empty else None,
                    "outcome_period_end": None,
                    "realized_metric_name": None,
                    "base_value": np.nan,
                    "outcome_value": np.nan,
                    "realized_change": np.nan,
                    "validation_status": "pending_future_period",
                }
            )
            continue

        base_row = prior_or_curr.iloc[-1]
        next_row = subsequent.iloc[0]

        ctype = claim["claim_type"]
        exp_dir = claim["expected_direction"]

        metric_name = "revenue_num"
        if ctype in ("margin_expansion", "cost_efficiency"):
            metric_name = (
                "operating_margin"
                if pd.notna(base_row["operating_margin"]) and pd.notna(next_row["operating_margin"])
                else "gross_margin"
            )
        elif ctype == "capex_investment":
            metric_name = "capex_abs"
        elif ctype == "working_capital_inventory":
            metric_name = (
                "inventory_to_revenue"
                if pd.notna(base_row["inventory_to_revenue"]) and pd.notna(next_row["inventory_to_revenue"])
                else "cfo_margin"
            )

        base_val = float(base_row[metric_name]) if pd.notna(base_row[metric_name]) else np.nan
        next_val = float(next_row[metric_name]) if pd.notna(next_row[metric_name]) else np.nan

        if np.isnan(base_val) or np.isnan(next_val):
            results.append(
                {
                    **claim.to_dict(),
                    "claim_horizon_type": horizon_type,
                    "outcome_frequency": "annual_10k",
                    "period_comparable": False,
                    "comparability_note": "realized_metric_missing_in_panel",
                    "base_period_end": base_row["period_end"],
                    "outcome_period_end": next_row["period_end"],
                    "realized_metric_name": metric_name,
                    "base_value": base_val,
                    "outcome_value": next_val,
                    "realized_change": np.nan,
                    "validation_status": "unavailable_realized_metric",
                }
            )
            continue

        if metric_name in ("revenue_num", "capex_abs"):
            change = (next_val - base_val) / abs(base_val) if abs(base_val) > 1e-9 else np.nan
            tol = 0.01
        else:
            change = next_val - base_val
            tol = 0.002

        # Check period & horizon comparability before classifying
        if form_type.upper().startswith("10-Q"):
            period_comparable = False
            note = "non_comparable_10q_intra_year_claim_vs_annual_10k_panel"
            status = "requires_review"
        elif horizon_type == "quarterly_or_ytd":
            period_comparable = False
            note = "non_comparable_quarterly_or_ytd_claim_horizon_vs_annual_outcome"
            status = "requires_review"
        elif _RETROSPECTIVE_RE.search(claim_text):
            period_comparable = False
            note = "retrospective_statement_not_forward_claim"
            status = "requires_review"
        else:
            period_comparable = True
            note = "annual_10k_to_subsequent_annual_10k_comparable"

            if np.isnan(change):
                status = "unavailable_realized_metric"
            elif exp_dir == "neutral":
                status = "neutral"
            elif ctype == "capex_investment":
                if _EXPLICIT_CAPEX_DIR_RE.search(claim_text):
                    if exp_dir == "up":
                        status = "supported" if change > tol else ("contradicted" if change < -tol else "neutral")
                    else:
                        status = "supported" if change < -tol else ("contradicted" if change > tol else "neutral")
                elif _CONTINUE_INVEST_CAPEX_RE.search(claim_text) and change > tol:
                    status = "partially_supported"
                    note = "ongoing_capex_investment_without_explicit_pct_target"
                else:
                    status = "requires_review"
                    note = "capex_mention_without_explicit_directional_guidance"
            elif ctype == "cost_efficiency":
                if _RESTRUCTURING_COST_RE.search(claim_text) or _CUSTOMER_DISCIPLINE_RE.search(claim_text):
                    status = "requires_review"
                    note = "confounded_restructuring_expense_or_external_customer_discipline"
                elif _MARGIN_OR_COST_ACTION_RE.search(claim_text):
                    # Cost efficiency / SG&A reduction targets profitability improvement (margin UP)
                    status = "supported" if change > tol else ("contradicted" if change < -tol else "neutral")
                else:
                    status = "requires_review"
                    note = "generic_cost_or_strategy_statement_requires_review"
            elif ctype == "margin_expansion":
                if _VOLATILE_MACRO_RE.search(claim_text):
                    status = "requires_review"
                    note = "macro_volatility_commentary_not_directional_margin_claim"
                elif exp_dir == "up":
                    status = "supported" if change > tol else ("contradicted" if change < -tol else "neutral")
                else:
                    status = "supported" if change < -tol else ("contradicted" if change > tol else "neutral")
            elif ctype == "working_capital_inventory":
                if _INVENTORY_UNRELATED_RE.search(claim_text):
                    status = "requires_review"
                    note = "non_efficiency_inventory_or_tax_statement"
                elif exp_dir == "down":
                    status = "supported" if change < -tol else ("contradicted" if change > tol else "neutral")
                else:
                    status = "requires_review"
                    note = "inventory_expansion_cannot_be_judged_by_turnover_ratio_alone"
            else:
                # revenue_growth, demand_outlook
                if exp_dir == "up":
                    status = "supported" if change > tol else ("contradicted" if change < -tol else "neutral")
                elif exp_dir == "down":
                    status = "supported" if change < -tol else ("contradicted" if change > tol else "neutral")
                else:
                    status = "neutral"

        results.append(
            {
                **claim.to_dict(),
                "claim_horizon_type": horizon_type,
                "outcome_frequency": "annual_10k",
                "period_comparable": period_comparable,
                "comparability_note": note,
                "base_period_end": base_row["period_end"],
                "outcome_period_end": next_row["period_end"],
                "realized_metric_name": metric_name,
                "base_value": base_val,
                "outcome_value": next_val,
                "realized_change": change,
                "validation_status": status,
            }
        )

    return pd.DataFrame(results)
