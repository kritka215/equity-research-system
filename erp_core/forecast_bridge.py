"""
RESEARCH-TO-MODEL FORECAST BRIDGE (company-agnostic, strictly non-destructive).

Connects Phase 4 industry/competitive evidence to Phase 2 forecast assumptions
without ever modifying Phase 1 or Phase 2 files or auto-applying adjustments.
Every proposal defaults to approval_status='PENDING_ANALYST_REVIEW'.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict, replace
from pathlib import Path
import numpy as np
import pandas as pd

from erp_core import forecast as fc, dcf

VALID_EVIDENCE_TYPES = {
    "FACT", "DERIVED_FACT", "THIRD_PARTY_ESTIMATE", "ASSUMPTION", "ANALYST_JUDGMENT"
}
VALID_APPROVAL_STATUSES = {"PENDING_ANALYST_REVIEW", "APPROVED", "REJECTED"}

EVIDENCE_REQUIRED_COLS = [
    "finding_id", "source_id", "source_url", "source_name", "publication_date",
    "retrieval_date", "observation_date", "evidence_type", "evidence_tier",
    "confidence", "methodology", "limitations", "financial_transmission_channel",
    "relevant_forecast_driver",
]


@dataclass
class EvidenceRecord:
    finding_id: str
    source_id: str
    source_url: str
    source_name: str
    publication_date: str
    retrieval_date: str
    observation_date: str
    evidence_type: str
    evidence_tier: str
    confidence: str
    methodology: str
    limitations: str
    financial_transmission_channel: str
    relevant_forecast_driver: str

    def __post_init__(self) -> None:
        if self.evidence_type not in VALID_EVIDENCE_TYPES:
            raise ValueError(f"Invalid evidence_type '{self.evidence_type}'. Must be one of {sorted(VALID_EVIDENCE_TYPES)}")
        if not str(self.source_url).strip():
            raise ValueError(f"EvidenceRecord {self.finding_id}: source_url cannot be empty.")


@dataclass
class BridgeProposal:
    bridge_id: str
    finding_id: str
    target_scenario: str
    driver_name: str
    fiscal_years: str
    phase2_baseline_value: float
    proposed_adjustment: float
    proposed_new_value: float
    uncertainty_low: float
    uncertainty_high: float
    confidence: str
    rationale: str
    approval_status: str = "PENDING_ANALYST_REVIEW"

    def __post_init__(self) -> None:
        if self.approval_status not in VALID_APPROVAL_STATUSES:
            raise ValueError(f"Invalid approval_status: {self.approval_status}")
        if abs((self.phase2_baseline_value + self.proposed_adjustment) - self.proposed_new_value) > 1e-6:
            raise ValueError(
                f"BridgeProposal {self.bridge_id}: baseline + adjustment != proposed_new_value"
            )


def validate_evidence_table(df: pd.DataFrame) -> None:
    missing = set(EVIDENCE_REQUIRED_COLS) - set(df.columns)
    if missing:
        raise ValueError(f"Evidence register missing required columns: {sorted(missing)}")
    for col in ("finding_id", "source_id", "source_url", "evidence_type", "observation_date"):
        if df[col].isna().any() or (df[col].astype(str).str.strip() == "").any():
            raise ValueError(f"Evidence register has empty values in '{col}'")
    bad_types = set(df["evidence_type"].unique()) - VALID_EVIDENCE_TYPES
    if bad_types:
        raise ValueError(f"Invalid evidence_type(s): {sorted(bad_types)}")


def build_bridge_dataframe(
    proposals: list[BridgeProposal],
    evidence_df: pd.DataFrame,
    phase2_assumptions_path: Path | None = None,
) -> pd.DataFrame:
    """
    Validate proposals against the evidence register and (optionally) Phase 2's
    saved forecast_assumptions.csv read-only. Never modifies Phase 2 files.
    """
    validate_evidence_table(evidence_df)
    ev_ids = set(evidence_df["finding_id"])
    for p in proposals:
        if p.finding_id not in ev_ids:
            raise ValueError(f"BridgeProposal {p.bridge_id} references unknown finding_id '{p.finding_id}'")

    df = pd.DataFrame([asdict(p) for p in proposals])

    if phase2_assumptions_path is not None and phase2_assumptions_path.exists():
        p2 = pd.read_csv(phase2_assumptions_path)
        for _, row in df.iterrows():
            yr = int(str(row["fiscal_years"]).split("-")[0])
            m = p2[(p2["scenario"] == row["target_scenario"]) & (p2["fiscal_year"] == yr)]
            if not m.empty and row["driver_name"] in m.columns:
                p2_val = float(m[row["driver_name"]].iloc[0])
                if abs(p2_val - float(row["phase2_baseline_value"])) > 1e-4:
                    raise ValueError(
                        f"Bridge {row['bridge_id']} baseline ({row['phase2_baseline_value']}) "
                        f"does not match Phase 2 {row['target_scenario']} FY{yr} {row['driver_name']} ({p2_val})."
                    )
    return df


def preview_dcf_impact_in_memory(
    hist: pd.DataFrame,
    base_assumptions: fc.Assumptions,
    driver_name: str,
    delta: float,
    wacc_rate: float,
    terminal_growth: float,
    valuation_date: str,
    fy_end_month: int,
    net_debt: float,
    shares_m: float,
) -> dict:
    """
    Non-destructive in-memory sensitivity preview: computes DCF value/share
    delta from shifting one driver without touching any saved Phase 1 or Phase 2 output.
    """
    base_res = fc.run_forecast(hist, base_assumptions)
    base_dcf = dcf.dcf_from_forecast(
        base_res, wacc_rate, terminal_growth, valuation_date, fy_end_month,
        net_debt, shares_m, terminal_method="gordon", mid_year=True,
    )
    shifted_asm = fc.shift(base_assumptions, ramp=False, **{driver_name: delta})
    new_res = fc.run_forecast(hist, shifted_asm)
    new_dcf = dcf.dcf_from_forecast(
        new_res, wacc_rate, terminal_growth, valuation_date, fy_end_month,
        net_debt, shares_m, terminal_method="gordon", mid_year=True,
    )
    return {
        "driver_name": driver_name,
        "delta": delta,
        "baseline_value_per_share": round(float(base_dcf["value_per_share"]), 2),
        "preview_value_per_share": round(float(new_dcf["value_per_share"]), 2),
        "implied_dcf_delta_per_share": round(float(new_dcf["value_per_share"] - base_dcf["value_per_share"]), 2),
    }
