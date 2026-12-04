"""Year-over-year risk factor diffing and category intensity timelines."""

from __future__ import annotations

import re
from typing import Any

import pandas as pd

_WORD_RE = re.compile(r"[a-z]{3,}")


def _token_shingles(text: str) -> set[str]:
    return set(_WORD_RE.findall(text.lower()))


def _jaccard(a: set[str], b: set[str]) -> float:
    if not a and not b:
        return 1.0
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def compute_yoy_risk_changes(
    risk_df: pd.DataFrame,
    unchanged_threshold: float = 0.85,
    modified_threshold: float = 0.35,
) -> pd.DataFrame:
    """Compare consecutive 10-K Item 1A filings per company to detect new, modified, and removed risks."""
    if risk_df.empty:
        return pd.DataFrame()

    annual = risk_df[risk_df["form_type"] == "10-K"].copy()
    if annual.empty:
        return pd.DataFrame()

    change_rows: list[dict[str, Any]] = []

    for ticker, t_grp in annual.groupby("ticker"):
        docs = (
            t_grp[["doc_id", "filing_date", "period_end", "fiscal_year"]]
            .drop_duplicates()
            .sort_values(["period_end", "filing_date"])
            .to_dict("records")
        )
        if len(docs) < 2:
            continue

        for i in range(1, len(docs)):
            prev_doc = docs[i - 1]
            curr_doc = docs[i]
            prev_items = t_grp[t_grp["doc_id"] == prev_doc["doc_id"]].reset_index(drop=True)
            curr_items = t_grp[t_grp["doc_id"] == curr_doc["doc_id"]].reset_index(drop=True)

            prev_shingles = [_token_shingles(t) for t in prev_items["text"]]
            curr_shingles = [_token_shingles(t) for t in curr_items["text"]]
            matched_prev: set[int] = set()

            for c_idx, c_row in curr_items.iterrows():
                c_sh = curr_shingles[c_idx]
                best_sim = 0.0
                best_p_idx = -1
                for p_idx, p_sh in enumerate(prev_shingles):
                    sim = _jaccard(c_sh, p_sh)
                    if sim > best_sim:
                        best_sim = sim
                        best_p_idx = p_idx

                if best_sim >= unchanged_threshold:
                    status = "unchanged"
                    matched_prev.add(best_p_idx)
                elif best_sim >= modified_threshold:
                    status = "materially_modified"
                    matched_prev.add(best_p_idx)
                else:
                    status = "new_risk"

                change_rows.append(
                    {
                        "ticker": ticker,
                        "prior_doc_id": prev_doc["doc_id"],
                        "current_doc_id": curr_doc["doc_id"],
                        "prior_period_end": prev_doc["period_end"],
                        "current_period_end": curr_doc["period_end"],
                        "current_filing_date": curr_doc["filing_date"],
                        "fiscal_year": curr_doc["fiscal_year"],
                        "risk_id": c_row["risk_id"],
                        "risk_category": c_row["risk_category"],
                        "change_type": status,
                        "similarity_score": round(best_sim, 4),
                        "risk_title": c_row["risk_title"],
                    }
                )

            # Detect removed risks from prior filing
            for p_idx, p_row in prev_items.iterrows():
                if p_idx not in matched_prev:
                    # Verify no high match in curr
                    best_curr = max((_jaccard(prev_shingles[p_idx], cs) for cs in curr_shingles), default=0.0)
                    if best_curr < modified_threshold:
                        change_rows.append(
                            {
                                "ticker": ticker,
                                "prior_doc_id": prev_doc["doc_id"],
                                "current_doc_id": curr_doc["doc_id"],
                                "prior_period_end": prev_doc["period_end"],
                                "current_period_end": curr_doc["period_end"],
                                "current_filing_date": curr_doc["filing_date"],
                                "fiscal_year": curr_doc["fiscal_year"],
                                "risk_id": p_row["risk_id"],
                                "risk_category": p_row["risk_category"],
                                "change_type": "removed_risk",
                                "similarity_score": round(best_curr, 4),
                                "risk_title": p_row["risk_title"],
                            }
                        )

    return pd.DataFrame(change_rows)


def build_risk_category_timeline(risk_df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate risk paragraph counts and shares by (ticker, period_end, risk_category)."""
    if risk_df.empty:
        return pd.DataFrame()

    agg = (
        risk_df.groupby(
            ["ticker", "sector", "doc_id", "form_type", "filing_date", "period_end", "fiscal_year", "risk_category"],
            dropna=False,
            as_index=False,
        )
        .agg(
            risk_paragraph_count=("risk_id", "count"),
            risk_word_count=("word_count", "sum"),
            high_severity_count=("severity_cue", lambda s: int((s == "high").sum())),
        )
    )
    doc_totals = agg.groupby("doc_id")["risk_paragraph_count"].transform("sum").clip(lower=1)
    agg["category_share"] = agg["risk_paragraph_count"] / doc_totals
    return agg.sort_values(["ticker", "period_end", "risk_paragraph_count"], ascending=[True, True, False])
