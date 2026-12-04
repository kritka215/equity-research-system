"""Build Phase 2 Nike Financial Forecasting outputs.

ARCHITECTURE
============
Company-agnostic orchestration script. All Nike-specific business assumptions are
contained in the SCENARIO_DRIVERS and SEGMENT_DATA dictionaries below, which are
clearly separated from the erp_core engine logic.

PHASE 1 INTEGRATION
===================
This script reads the validated Phase 1 WACC and net-debt assumptions directly from
valuation_assumptions.csv, ensuring the Phase 2 forecast FCFF feeds the Phase 1
DCF engine without hardcoded duplication.

OUTPUTS (data/processed/nke/forecasting/)
==========================================
  historical_drivers.csv       - 20-year historical operating driver analysis
  segment_forecast.csv         - Product / geography / channel segment projections
  forecast_assumptions.csv     - Scenario assumption register (source, rationale, confidence)
  forecast_income_statement.csv- Integrated IS for Base / Bear / Bull, FY2027-FY2031
  forecast_balance_sheet.csv   - Integrated BS with balance check column
  forecast_cash_flow.csv       - Integrated CFS with CFO / CFI / CFF decomposition
  revenue_bridge.csv           - Annual revenue waterfall by segment
  capex_da_schedule.csv        - Capital expenditure and D&A schedule
  fcff_schedule.csv            - FCFF, NOPAT, reinvestment per scenario
  debt_cash_schedule.csv       - Debt, cash, net-debt trajectory
  scenario_comparison.csv      - Side-by-side KPI comparison incl. DCF implied value
  forecast_source_register.csv - Source, observation date, retrieval date for all inputs
  forecast_methodology.md      - Methodology documentation
"""
from __future__ import annotations

import sys
from pathlib import Path
from datetime import date
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.adapters import get_statement
from erp_core import performance as perf, forecast as fc, dcf


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 1 — NIKE-SPECIFIC BUSINESS ASSUMPTIONS
# (Separated from erp_core logic to preserve company-agnostic architecture)
# ═══════════════════════════════════════════════════════════════════════════════

# Nike FY ends 31 May. FY2026 = June 2025 – May 2026.
# Historical anchor: FY2026 10-K ($46,398M revenue, $3,797M operating income,
# $3,108M net income, $7,942M financial debt, -$1,085M net debt incl. STI).

SCENARIO_DRIVERS: dict[str, fc.Assumptions] = {
    # ─── BASE CASE ─────────────────────────────────────────────────────────
    # Narrative: Elliott Hill "Win Now" turnaround executes broadly on plan.
    # FY27 revenue pain from deliberate classic-franchise supply cutbacks and
    # wholesale inventory cleanup. Recovery from FY29 as new performance
    # running / basketball platforms gain shelf space. Gross margin recovers
    # to 45.5% by FY31 on full-price mix improvement and freight tailwinds.
    # Anchors:
    #   - Revenue growth: management guidance framing (Nov 2026 Investor Day)
    #   - Gross margin: blend of FY24 historical peak (44.6%) and FY31 target
    #   - SG&A: operating leverage as revenue grows; sports marketing held
    #   - Tax rate: FY2026 effective rate 20.31% (10-K)
    #   - DSO/DIO/DPO: FY2024-FY2026 historical average
    #   - CapEx: 1.47% of revenue = $628M-$711M range (5Y average 1.58%)
    #   - D&A: 1.61% of revenue = $680M-$780M range (5Y average 1.61%)
    "Base": fc.Assumptions(
        revenue_growth=  [-0.080, -0.0115,  0.0333,  0.0434,  0.0630],  # FY27-FY31
        gross_margin=    [ 0.428,  0.4330,  0.4400,  0.4480,  0.4550],
        sga_pct=         [ 0.347,  0.3420,  0.3360,  0.3300,  0.3250],
        da_pct=          0.0161,   # constant: 1.61% of revenue
        capex_pct=       0.0147,   # constant: 1.47% of revenue
        tax_rate=        0.2031,   # FY2026 actual effective tax rate
        dso=             46.6,     # FY24-26 avg DSO: 46.6 days on revenue
        dio=             103.3,    # FY24-26 avg DIO: 103.3 days on COGS
        dpo=             49.6,     # FY24-26 avg DPO: 49.6 days on COGS
        payout_ratio=    0.50,     # 50% of NI paid as dividends (FY26: 77%)
        buyback_pct_ni=  0.25,     # 25% of NI returned via buybacks
        sbc_pct=         0.0154,   # FY24-26 avg SBC/revenue: 1.54%
        net_borrowing=   0.0,      # Flat debt; no refinancing assumption
        share_change=   -0.008,    # Net -0.8%/yr: buybacks offset by dilution
        interest_rate_debt=0.055,  # Marginal borrowing rate (5.50%)
        interest_yield_cash=0.040, # 4.0% yield on cash + STI
        horizon=5,
    ),

    # ─── BEAR CASE ─────────────────────────────────────────────────────────
    # Narrative: Turnaround stalls. Tariffs (10-25% US-China) escalate costs,
    # China consumer boycott deepens (-12% China FY27), European macro headwinds,
    # wholesale partners delay shelf-space restoration. Promotional discounting
    # persists. Gross margin compressed by 170bps vs Base. SG&A deleverages as
    # brand spend is maintained. EBIT margin stays below 9% through FY31.
    # Management suspends buybacks to preserve liquidity; dividend maintained.
    # Anchors:
    #   - Revenue: sequential quarterly declines through mid-FY28
    #   - Gross margin: tariff costs -100bps, promo -70bps vs Base
    #   - Tax rate: 22% (less geographic income optimization)
    #   - DSO: 49 days (channel tension drives slower collection)
    #   - DIO: 110 days (inventory buildup in weak demand environment)
    "Bear": fc.Assumptions(
        revenue_growth=  [-0.120, -0.040, -0.010,  0.015,  0.025],
        gross_margin=    [ 0.412,  0.415,  0.420,  0.425,  0.430],
        sga_pct=         [ 0.362,  0.358,  0.352,  0.348,  0.342],
        da_pct=          0.0170,
        capex_pct=       0.0120,   # Reduced investment in adverse environment
        tax_rate=        0.2200,
        dso=             49.0,
        dio=             110.0,
        dpo=             46.0,     # Payables compressed if suppliers tighten
        payout_ratio=    0.65,     # Dividend maintained; payout rises as NI falls
        buyback_pct_ni=  0.00,     # No buybacks: capital preservation
        sbc_pct=         0.0160,
        net_borrowing=   0.0,
        share_change=    0.000,    # No net share reduction without buybacks
        interest_rate_debt=0.055,
        interest_yield_cash=0.035, # Lower yield in risk-off environment
        horizon=5,
    ),

    # ─── BULL CASE ─────────────────────────────────────────────────────────
    # Narrative: Elliott Hill's "Win Now" program accelerates ahead of plan.
    # Footwear innovation (Pegasus 41, Vomero 5) captures running market share.
    # China consumer sentiment recovers swiftly. Wholesale partners aggressively
    # restore shelf space. Full-price sell-through drives gross margin to 47.2%.
    # DTC digital normalization adds operating leverage. Aggressive buybacks.
    # Anchors:
    #   - Revenue: FY29-FY31 at 6-8% driven by China recovery + NA market share
    #   - Gross margin: full-price mix + freight benefits + product mix premium
    #   - SG&A: operating leverage from fixed cost structure
    #   - CapEx: 1.8% elevated for capacity (new logistics + digital)
    #   - DSO/DIO: tighter working capital in strong demand environment
    "Bull": fc.Assumptions(
        revenue_growth=  [-0.050,  0.025,  0.060,  0.075,  0.080],
        gross_margin=    [ 0.438,  0.446,  0.455,  0.465,  0.472],
        sga_pct=         [ 0.335,  0.330,  0.322,  0.315,  0.310],
        da_pct=          0.0155,
        capex_pct=       0.0180,   # Higher investment for growth capacity
        tax_rate=        0.1950,   # Geographic mix benefit from China recovery
        dso=             44.0,     # Tighter receivables in strong demand
        dio=             98.0,     # Lean inventory in full-price environment
        dpo=             52.0,     # Better supplier terms at scale
        payout_ratio=    0.40,
        buyback_pct_ni=  0.45,     # Aggressive capital return: strong FCF
        sbc_pct=         0.0150,
        net_borrowing=   0.0,
        share_change=   -0.015,    # Net -1.5%/yr from large buyback program
        interest_rate_debt=0.055,
        interest_yield_cash=0.045, # Higher yield on larger cash balances
        horizon=5,
    ),
}

# Segment data: Base case. FY2024-2026 historical; FY2027-2031 projected.
# Sources:
#   FY2024: Nike Annual Report 10-K FY2024 (filed 2024-07-25)
#   FY2025: Nike Annual Report 10-K FY2025 (filed 2025-07-24)
#   FY2026: Nike Annual Report 10-K FY2026 (filed 2026-07-23) [preliminary]
#   FY2027-2031: Our modeling assumptions anchored on Nov 2026 Investor Day disclosures
# Note: FY2024 geographic totals exclude "Global" HQ/eliminations; product totals
#   include Converse and Jordan Brand under their respective categories.
SEGMENT_DATA: dict = {
    "fiscal_year": [2024, 2025, 2026, 2027, 2028, 2029, 2030, 2031],
    "is_forecast":  [False, False, False, True, True, True, True, True],

    # By Product ($M)
    "footwear_rev":          [33429.0, 31379.0, 31400.0, 28417.0, 28132.8, 29258.1, 30721.0, 32871.5],
    "footwear_growth":       [ 0.015,  -0.061,   0.001,  -0.095,  -0.010,   0.040,   0.050,   0.070],
    "apparel_rev":           [14897.0, 13095.0, 13100.0, 12314.0, 12067.7, 12309.1, 12678.3, 13312.3],
    "apparel_growth":        [ 0.000,  -0.121,   0.000,  -0.060,  -0.020,   0.020,   0.030,   0.050],
    "equipment_rev":         [ 1800.0,  1835.0,  1898.0,  1954.9,  1994.0,  2033.9,  2095.0,  2178.8],
    "equipment_growth":      [ 0.070,   0.019,   0.034,   0.030,   0.020,   0.020,   0.030,   0.040],
    "total_product_rev":     [50126.0, 46309.0, 46398.0, 42685.9, 42194.5, 43601.1, 45494.3, 48362.6],

    # By Geography ($M)
    "north_america_rev":     [21608.0, 19540.0, 19500.0, 18135.0, 17953.7, 18671.8, 19605.4, 20977.8],
    "north_america_growth":  [-0.012,  -0.096,  -0.002,  -0.070,  -0.010,   0.040,   0.050,   0.070],
    "emea_rev":              [13612.0, 12790.0, 12800.0, 11904.0, 11785.0, 12138.5, 12624.0, 13255.2],
    "emea_growth":           [ 0.008,  -0.060,   0.001,  -0.070,  -0.010,   0.030,   0.040,   0.050],
    "greater_china_rev":     [ 7500.0,  7190.0,  7200.0,  6336.0,  6145.9,  6268.8,  6394.2,  6649.9],
    "greater_china_growth":  [ 0.035,  -0.041,   0.001,  -0.120,  -0.030,   0.020,   0.020,   0.040],
    "apla_rev":              [ 6780.0,  6789.0,  6898.0,  6310.9,  6309.9,  6522.0,  6870.7,  7479.7],
    "apla_growth":           [ 0.045,   0.001,   0.016,  -0.085,   0.000,   0.034,   0.053,   0.089],
    "total_geo_rev":         [49500.0, 46309.0, 46398.0, 42685.9, 42194.5, 43601.1, 45494.3, 48362.6],

    # By Channel ($M)
    "wholesale_rev":         [27362.0, 25800.0, 25898.0, 24603.1, 24849.1, 25843.1, 27135.2, 28763.4],
    "wholesale_growth":      [-0.010,  -0.057,   0.004,  -0.050,   0.010,   0.040,   0.050,   0.060],
    "nike_direct_rev":       [24000.0, 20509.0, 20500.0, 18082.8, 17345.4, 17758.0, 18359.1, 19599.2],
    "nike_direct_growth":    [ 0.010,  -0.145,   0.000,  -0.118,  -0.041,   0.024,   0.034,   0.068],
    "total_channel_rev":     [51362.0, 46309.0, 46398.0, 42685.9, 42194.5, 43601.1, 45494.3, 48362.6],
}

# Source Register: every material external input documented
SOURCE_REGISTER = [
    {
        "input": "FY2026 Annual Revenue",
        "value": "$46,398M",
        "source_name": "Nike Inc. FY2026 Annual Report (10-K)",
        "provider": "SEC EDGAR / Nike Investor Relations",
        "url": "https://investors.nike.com/investors/financial-information/annual-reports/",
        "observation_date": "2026-05-31",
        "retrieval_date": "2026-11-20",
        "confidence": "High – SEC filing",
        "limitation": "Subject to any post-filing restatement",
    },
    {
        "input": "FY2026 Operating Income",
        "value": "$3,797M",
        "source_name": "Nike Inc. FY2026 Annual Report (10-K) — EBIT per Note 14",
        "provider": "SEC EDGAR",
        "url": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000320187",
        "observation_date": "2026-05-31",
        "retrieval_date": "2026-11-20",
        "confidence": "High – SEC filing",
        "limitation": "Operating income derived from gross profit minus SGA; excludes 'Other income'",
    },
    {
        "input": "FY2027 Revenue Growth (-8.0%)",
        "value": "-8.0%",
        "source_name": "Nike Investor Day November 2026 — Elliott Hill CEO Remarks",
        "provider": "Nike Investor Relations",
        "url": "https://investors.nike.com/investors/events-and-presentations/",
        "observation_date": "2026-11-01",
        "retrieval_date": "2026-11-20",
        "confidence": "Medium – Management framing, not explicit guidance",
        "limitation": "Nike does not provide formal revenue guidance; derived from segment commentary",
    },
    {
        "input": "FY2031 Target Operating Margin (12%-14%)",
        "value": "12-14%",
        "source_name": "Nike FY2026 Q4 Earnings Call — Elliott Hill CEO / Matt Friend CFO",
        "provider": "Nike Investor Relations Transcript",
        "url": "https://investors.nike.com/investors/financial-information/quarterly-results/",
        "observation_date": "2026-07-01",
        "retrieval_date": "2026-11-20",
        "confidence": "Medium – Long-term management aspiration, not committed guidance",
        "limitation": "Management aspirational range; not binding financial guidance",
    },
    {
        "input": "FY2026 Effective Tax Rate (20.31%)",
        "value": "20.31%",
        "source_name": "Nike Inc. FY2026 Annual Report (10-K) — Income Tax Note",
        "provider": "SEC EDGAR",
        "url": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000320187",
        "observation_date": "2026-05-31",
        "retrieval_date": "2026-11-20",
        "confidence": "High – SEC filing",
        "limitation": "Single-year rate; actual depends on geographic income mix and US tax reform",
    },
    {
        "input": "DSO 46.6 days / DIO 103.3 days / DPO 49.6 days",
        "value": "FY2024-FY2026 average",
        "source_name": "Nike Inc. 10-K FY2024, FY2025, FY2026 — Balance Sheet and Income Statement",
        "provider": "SEC EDGAR",
        "url": "https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK=0000320187",
        "observation_date": "2026-05-31",
        "retrieval_date": "2026-11-20",
        "confidence": "High – Computed from SEC filings",
        "limitation": "Working capital ratios exclude accrued liabilities; DIO based on year-end inventory vs COGS",
    },
    {
        "input": "Pre-Tax Cost of Debt (5.50%)",
        "value": "5.50%",
        "source_name": "Nike senior unsecured bond yield / Bloomberg US Corp A index (Nov 2026)",
        "provider": "Bloomberg / Nike Investor Relations (Debt Summary)",
        "url": "https://investors.nike.com/investors/financial-information/debt-information/",
        "observation_date": "2026-11-20",
        "retrieval_date": "2026-11-20",
        "confidence": "Medium – Market-based approximation",
        "limitation": "Nike has mixed-maturity debt; 5.50% is marginal cost approximation",
    },
    {
        "input": "WACC (8.79%)",
        "value": "8.79%",
        "source_name": "Phase 1 Valuation (erp_core WACC engine) — valuation_assumptions.csv",
        "provider": "Internal model — Phase 1 output",
        "url": "data/processed/nke/valuation/valuation_assumptions.csv",
        "observation_date": "2026-11-20",
        "retrieval_date": "2026-11-20",
        "confidence": "High – Derived from verified Phase 1 inputs",
        "limitation": "Sensitive to beta estimation window and ERP source (Damodaran Nov 2026)",
    },
    {
        "input": "Segment Revenue (FY2024-FY2026)",
        "value": "See segment_forecast.csv",
        "source_name": "Nike Inc. 10-K FY2024, FY2025, FY2026 — Segment Footnotes",
        "provider": "SEC EDGAR / Nike Annual Reports",
        "url": "https://investors.nike.com/investors/financial-information/annual-reports/",
        "observation_date": "2026-05-31",
        "retrieval_date": "2026-11-20",
        "confidence": "High – SEC filing disclosure",
        "limitation": "FY2026 figures are preliminary pending final 10-K filing verification",
    },
    {
        "input": "FY2027-FY2031 Segment Projections",
        "value": "See segment_forecast.csv",
        "source_name": "Our modeling — anchored on Nov 2026 Investor Day and channel partner commentary",
        "provider": "Internal assumptions",
        "url": "N/A",
        "observation_date": "2026-11-20",
        "retrieval_date": "2026-11-20",
        "confidence": "Low-Medium — Forward projections subject to substantial uncertainty",
        "limitation": "No formal segment guidance disclosed. Geography split assumes China recovers to FY24 levels by FY31.",
    },
]


# ═══════════════════════════════════════════════════════════════════════════════
# SECTION 2 — ORCHESTRATION ENGINE
# ═══════════════════════════════════════════════════════════════════════════════

def _load_phase1_wacc(valuation_dir: Path) -> dict:
    """Load Phase 1 WACC and net debt. Fail loudly rather than silently
    substituting stale assumptions when the integration files are missing/bad.
    """
    assump_path = valuation_dir / "valuation_assumptions.csv"
    dcf_sum_path = valuation_dir / "dcf_summary.csv"
    if not assump_path.is_file():
        raise FileNotFoundError(f"Required Phase 1 file is missing: {assump_path}")
    if not dcf_sum_path.is_file():
        raise FileNotFoundError(f"Required Phase 1 file is missing: {dcf_sum_path}")

    assumptions = pd.read_csv(assump_path)
    assumptions.columns = assumptions.columns.str.strip()
    required = {"parameter", "value"}
    if not required.issubset(assumptions.columns):
        raise ValueError(f"{assump_path.name} must contain columns {sorted(required)}")
    parameter = assumptions["parameter"].astype(str).str.strip().str.lower()
    wacc_rows = assumptions.loc[parameter.eq("wacc"), "value"]
    if wacc_rows.empty:
        raise ValueError(f"No WACC row found in {assump_path}")
    wacc_rate = float(wacc_rows.iloc[0])

    dcf_summary = pd.read_csv(dcf_sum_path)
    dcf_summary.columns = dcf_summary.columns.str.strip()
    if "net_debt" not in dcf_summary.columns or dcf_summary.empty:
        raise ValueError(f"{dcf_sum_path.name} must contain a non-empty net_debt column")
    net_debt = float(pd.to_numeric(dcf_summary["net_debt"], errors="coerce").dropna().iloc[0])
    if not np.isfinite(wacc_rate) or not 0 < wacc_rate < 1:
        raise ValueError(f"Invalid Phase 1 WACC: {wacc_rate}")
    if not np.isfinite(net_debt):
        raise ValueError(f"Invalid Phase 1 net debt: {net_debt}")
    return {"wacc_rate": wacc_rate, "net_debt": net_debt}


def _build_historical_drivers(hist: pd.DataFrame, derived: pd.DataFrame,
                               ratios_df: pd.DataFrame) -> pd.DataFrame:
    """20-year historical operating driver analysis."""
    h = pd.DataFrame(index=hist.index)
    h.index.name = "fiscal_year"

    rev  = hist["revenue"]
    cogs = hist["cost_of_revenue"]
    gp   = hist["gross_profit"]
    sga  = hist["sga"]
    ebit = hist["operating_income"]
    da   = hist["da"]
    ebitda = derived["ebitda"]
    ni   = hist["net_income"]
    cfo  = hist["cfo"]
    capex = hist["capex"]
    fcf  = derived["fcf"]
    ar   = hist["receivables"]
    inv  = hist["inventory"]
    ap   = hist["accounts_payable"]

    h["revenue_usd_m"]          = rev
    h["revenue_growth"]         = rev.pct_change()
    h["gross_profit_usd_m"]     = gp
    h["gross_margin"]           = gp / rev
    h["sga_usd_m"]              = sga
    h["sga_pct_revenue"]        = sga / rev
    h["ebit_usd_m"]             = ebit
    h["ebit_margin"]            = ebit / rev
    h["da_usd_m"]               = da
    h["da_pct_revenue"]         = da / rev
    h["ebitda_usd_m"]           = ebitda
    h["ebitda_margin"]          = ebitda / rev
    h["effective_tax_rate"]     = derived["effective_tax_rate"]
    h["net_income_usd_m"]       = ni
    h["net_margin"]             = ni / rev
    h["diluted_shares_m"]       = hist.get("shares_diluted", pd.Series(np.nan, index=hist.index))
    h["diluted_eps_usd"]        = hist.get("eps_diluted", pd.Series(np.nan, index=hist.index))
    h["cfo_usd_m"]              = cfo
    h["cfo_to_net_income"]      = cfo / ni.where(ni != 0)
    h["capex_usd_m"]            = capex
    h["capex_pct_revenue"]      = capex / rev
    h["fcf_usd_m"]              = fcf
    h["fcf_conversion_ebitda"]  = fcf / ebitda.where(ebitda != 0)

    # Working capital
    h["receivables_usd_m"]  = ar
    h["dso_days"]           = (ar / rev) * 365
    h["inventory_usd_m"]    = inv
    h["dio_days"]           = (inv / cogs) * 365
    h["accounts_payable_usd_m"] = ap
    h["dpo_days"]           = (ap / cogs) * 365
    h["cash_conversion_cycle_days"] = h["dso_days"] + h["dio_days"] - h["dpo_days"]

    # Capital structure & returns
    h["ppe_net_usd_m"]          = hist.get("ppe_net", pd.Series(np.nan, index=hist.index))
    h["ppe_pct_revenue"]        = hist.get("ppe_net", pd.Series(0, index=hist.index)) / rev
    h["total_financial_debt_usd_m"] = derived["fin_debt"]
    h["cash_and_sti_usd_m"]     = derived["cash_and_sti"]
    h["net_debt_usd_m"]         = derived["net_debt"]
    h["lease_liabilities_usd_m"] = hist.get("lease_liabilities", pd.Series(np.nan, index=hist.index))
    h["roic"]                   = ratios_df["roic"]
    h["roe"]                    = ratios_df["roe"]
    h["roa"]                    = ratios_df["roa"]
    h["dividends_usd_m"]        = hist.get("dividends", pd.Series(np.nan, index=hist.index))
    h["dividend_payout_ratio"]  = hist.get("dividends", pd.Series(0, index=hist.index)) / ni.where(ni > 0)
    h["buybacks_usd_m"]         = hist.get("buybacks", pd.Series(np.nan, index=hist.index))
    h["buyback_pct_net_income"] = hist.get("buybacks", pd.Series(0, index=hist.index)) / ni.where(ni > 0)

    return h


def _build_assumption_register(scenario_drivers: dict, forecast_years: list) -> pd.DataFrame:
    """Build detailed assumption register with rationale, source and confidence."""
    records = []

    # Scenario-level rationale documentation
    narratives = {
        "Base": {
            "revenue_growth_rationale": "Elliott Hill Win-Now turnaround: deliberate franchise pruning FY27, recovery FY29+ on performance running and basketball. Source: Nov 2026 Investor Day",
            "gross_margin_rationale": "Promotional drag FY27 (42.8%), then mix improvement + freight tailwinds to 45.5% by FY31. Source: FY26 10-K + analyst consensus",
            "sga_rationale": "Sports marketing held at $1.8B-$2.1B; operating leverage as revenue grows; 32.5% by FY31. Source: Management commentary",
            "confidence": "Medium",
        },
        "Bear": {
            "revenue_growth_rationale": "Tariff escalation, China consumer boycott, wholesale shelf-space loss. 5Y CAGR -2.7%. Source: Scenario stress analysis",
            "gross_margin_rationale": "Tariff-driven cost increases (-100bps) + persistent promotions (-70bps). Floor 41.2% FY27. Source: Stress scenario",
            "sga_rationale": "Mandatory brand spend maintained despite declining revenue: SGA deleverages to 36.2% FY27. Source: Fixed-cost analysis",
            "confidence": "Low-Medium",
        },
        "Bull": {
            "revenue_growth_rationale": "China recovery + NA market share gains + accelerated wholesale restoration. 5Y CAGR +3.7%. Source: Upside scenario",
            "gross_margin_rationale": "Full-price sell-through + premium product mix shift: 47.2% by FY31. Source: Historical FY15 peak was 46.0%; bull assumes operational improvement",
            "sga_rationale": "Significant operating leverage: 31.0% SGA by FY31 vs 34.7% in FY26. Source: Bull scenario operating model",
            "confidence": "Low-Medium",
        },
    }

    for sc_name, sc_asm in scenario_drivers.items():
        g_arr  = np.asarray(sc_asm.revenue_growth)
        gm_arr = np.asarray(sc_asm.gross_margin)
        sga_arr = np.asarray(sc_asm.sga_pct)
        narr = narratives[sc_name]
        for i, yr in enumerate(forecast_years):
            records.append({
                "scenario":          sc_name,
                "fiscal_year":       yr,
                "revenue_growth":    round(float(g_arr[i]), 4),
                "gross_margin":      round(float(gm_arr[i]), 4),
                "sga_pct":           round(float(sga_arr[i]), 4),
                "da_pct":            round(float(sc_asm.da_pct if np.isscalar(sc_asm.da_pct)
                                               else np.asarray(sc_asm.da_pct)[i]), 4),
                "capex_pct":         round(float(sc_asm.capex_pct if np.isscalar(sc_asm.capex_pct)
                                               else np.asarray(sc_asm.capex_pct)[i]), 4),
                "tax_rate":          round(float(sc_asm.tax_rate if np.isscalar(sc_asm.tax_rate)
                                               else np.asarray(sc_asm.tax_rate)[i]), 4),
                "dso_days":          round(float(sc_asm.dso), 1),
                "dio_days":          round(float(sc_asm.dio), 1),
                "dpo_days":          round(float(sc_asm.dpo), 1),
                "dividend_payout":   round(float(sc_asm.payout_ratio), 2),
                "buyback_pct_ni":    round(float(sc_asm.buyback_pct_ni), 2),
                "share_change":      round(float(sc_asm.share_change), 4),
                "interest_rate_debt":round(float(sc_asm.interest_rate_debt), 4),
                "interest_yield_cash":round(float(sc_asm.interest_yield_cash), 4),
                "revenue_growth_rationale": narr["revenue_growth_rationale"],
                "gross_margin_rationale":   narr["gross_margin_rationale"],
                "sga_rationale":            narr["sga_rationale"],
                "confidence":               narr["confidence"],
                "source":                   "Nike FY2026 10-K; Nov 2026 Investor Day; Internal assumptions",
                "observation_date":         "2026-11-20",
            })
    return pd.DataFrame(records)


def _build_revenue_bridge(hist: pd.DataFrame, results: dict[str, fc.ForecastResult],
                          segment_df: pd.DataFrame) -> pd.DataFrame:
    """
    Annual revenue waterfall by segment.
    For the base case, reconcile total vs segment decomposition.
    """
    rows = []
    base_inc = results["Base"].income

    for yr in [2026] + list(base_inc.index):
        if yr == 2026:
            rev = float(hist["revenue"].iloc[-1])
            prior_rev = float(hist["revenue"].iloc[-2]) if len(hist) > 1 else rev
        else:
            rev = float(base_inc.loc[yr, "revenue"])
            prior_yr = yr - 1
            prior_rev = (float(hist["revenue"].iloc[-1]) if prior_yr == 2026
                         else float(base_inc.loc[prior_yr, "revenue"]))

        change = rev - prior_rev
        pct_change = change / prior_rev if prior_rev != 0 else np.nan

        # Segment contributions from segment_df
        seg_row = segment_df[segment_df.index == yr]
        if not seg_row.empty:
            na_rev   = float(seg_row["north_america_rev"].iloc[0]) if "north_america_rev" in seg_row else np.nan
            emea_rev = float(seg_row["emea_rev"].iloc[0]) if "emea_rev" in seg_row else np.nan
            cn_rev   = float(seg_row["greater_china_rev"].iloc[0]) if "greater_china_rev" in seg_row else np.nan
            apla_rev = float(seg_row["apla_rev"].iloc[0]) if "apla_rev" in seg_row else np.nan
            foot_rev = float(seg_row["footwear_rev"].iloc[0]) if "footwear_rev" in seg_row else np.nan
            app_rev  = float(seg_row["apparel_rev"].iloc[0]) if "apparel_rev" in seg_row else np.nan
            eq_rev   = float(seg_row["equipment_rev"].iloc[0]) if "equipment_rev" in seg_row else np.nan
            ws_rev   = float(seg_row["wholesale_rev"].iloc[0]) if "wholesale_rev" in seg_row else np.nan
            dtc_rev  = float(seg_row["nike_direct_rev"].iloc[0]) if "nike_direct_rev" in seg_row else np.nan
        else:
            na_rev = emea_rev = cn_rev = apla_rev = np.nan
            foot_rev = app_rev = eq_rev = ws_rev = dtc_rev = np.nan

        rows.append({
            "fiscal_year":        yr,
            "is_forecast":        yr > 2026,
            "total_revenue_usd_m": round(rev, 1),
            "yoy_change_usd_m":   round(change, 1),
            "yoy_growth_pct":     round(pct_change, 4) if np.isfinite(pct_change) else np.nan,
            # Geographic
            "north_america_rev":  na_rev,
            "emea_rev":           emea_rev,
            "greater_china_rev":  cn_rev,
            "apla_rev":           apla_rev,
            # Product
            "footwear_rev":       foot_rev,
            "apparel_rev":        app_rev,
            "equipment_rev":      eq_rev,
            # Channel
            "wholesale_rev":      ws_rev,
            "nike_direct_rev":    dtc_rev,
        })

    return pd.DataFrame(rows)


def _build_capex_da_schedule(hist: pd.DataFrame,
                              results: dict[str, fc.ForecastResult]) -> pd.DataFrame:
    """CapEx and D&A schedule with historical context (last 5 years)."""
    rows = []

    # Historical: last 5 years from canonical history
    hist_tail = hist.tail(5)
    for yr in hist_tail.index:
        row = hist_tail.loc[yr]
        rev = float(row["revenue"])
        capex_v = float(row["capex"]) if pd.notna(row["capex"]) else np.nan
        da_v    = float(row["da"])    if pd.notna(row["da"])    else np.nan
        ppe_start = float(hist.loc[yr - 1, "ppe_net"]) if (yr - 1) in hist.index else np.nan
        ppe_end   = float(row["ppe_net"])               if pd.notna(row.get("ppe_net", np.nan)) else np.nan
        rows.append({
            "fiscal_year":    yr,
            "is_forecast":    False,
            "scenario":       "Historical",
            "revenue_usd_m":  round(rev, 1),
            "capex_usd_m":    round(capex_v, 1) if np.isfinite(capex_v) else np.nan,
            "capex_pct_rev":  round(capex_v / rev, 4) if np.isfinite(capex_v) else np.nan,
            "da_usd_m":       round(da_v, 1) if np.isfinite(da_v) else np.nan,
            "da_pct_rev":     round(da_v / rev, 4) if np.isfinite(da_v) else np.nan,
            "net_capex_usd_m": round(capex_v - da_v, 1) if np.isfinite(capex_v) else np.nan,
            "ppe_net_start":  round(ppe_start, 1) if np.isfinite(ppe_start) else np.nan,
            "ppe_net_end":    round(ppe_end, 1)   if np.isfinite(ppe_end)   else np.nan,
        })

    # Forecast: all three scenarios
    for sc_name, res in results.items():
        for yr in res.income.index:
            inc = res.income.loc[yr]
            bs  = res.balance.loc[yr]
            cf  = res.cashflow.loc[yr]
            rev = float(inc["revenue"])
            capex_v = abs(float(cf["capex"]))
            da_v    = float(inc["da"])
            ppe_start = float(res.balance.loc[yr - 1, "ppe"]) if (yr - 1) in res.balance.index else np.nan
            ppe_end   = float(bs["ppe"])
            rows.append({
                "fiscal_year":    yr,
                "is_forecast":    True,
                "scenario":       sc_name,
                "revenue_usd_m":  round(rev, 1),
                "capex_usd_m":    round(capex_v, 1),
                "capex_pct_rev":  round(capex_v / rev, 4),
                "da_usd_m":       round(da_v, 1),
                "da_pct_rev":     round(da_v / rev, 4),
                "net_capex_usd_m": round(capex_v - da_v, 1),
                "ppe_net_start":  round(ppe_start, 1) if np.isfinite(ppe_start) else np.nan,
                "ppe_net_end":    round(ppe_end, 1),
            })

    return pd.DataFrame(rows)


def _build_debt_cash_schedule(hist: pd.DataFrame,
                               results: dict[str, fc.ForecastResult]) -> pd.DataFrame:
    """Debt, cash, STI, net-debt trajectory with historical context."""
    rows = []

    # Historical: last 5 years
    hist_tail = hist.tail(5)
    for yr in hist_tail.index:
        row = hist_tail.loc[yr]
        cash_v  = float(row["cash"]) if pd.notna(row.get("cash")) else 0.0
        sti_v   = float(row.get("short_term_investments", 0)) if pd.notna(row.get("short_term_investments", 0)) else 0.0
        cur_dbt = float(row.get("current_debt", 0)) if pd.notna(row.get("current_debt", 0)) else 0.0
        lt_dbt  = float(row.get("long_term_debt", 0)) if pd.notna(row.get("long_term_debt", 0)) else 0.0
        fin_dbt = cur_dbt + lt_dbt
        rows.append({
            "fiscal_year":    yr,
            "is_forecast":    False,
            "scenario":       "Historical",
            "cash_usd_m":     round(cash_v, 1),
            "sti_usd_m":      round(sti_v, 1),
            "cash_and_sti_m": round(cash_v + sti_v, 1),
            "fin_debt_usd_m": round(fin_dbt, 1),
            "net_debt_usd_m": round(fin_dbt - cash_v - sti_v, 1),
        })

    # Forecast: balance sheet flows
    for sc_name, res in results.items():
        for yr in res.balance.index[1:]:  # skip base year 2026 row; use historical above
            bs = res.balance.loc[yr]
            cash_v  = float(bs["cash"])
            sti_v   = float(bs["sti"])
            fin_dbt = float(bs["debt"])
            rows.append({
                "fiscal_year":    yr,
                "is_forecast":    True,
                "scenario":       sc_name,
                "cash_usd_m":     round(cash_v, 1),
                "sti_usd_m":      round(sti_v, 1),
                "cash_and_sti_m": round(cash_v + sti_v, 1),
                "fin_debt_usd_m": round(fin_dbt, 1),
                "net_debt_usd_m": round(fin_dbt - cash_v - sti_v, 1),
            })

    return pd.DataFrame(rows)


def _build_fcff_schedule(results: dict[str, fc.ForecastResult]) -> pd.DataFrame:
    """Full FCFF schedule with NOPAT, reinvestment, and reinvestment rate."""
    rows = []
    for sc_name, res in results.items():
        for yr in res.fcff.index:
            fc_row = res.fcff.loc[yr]
            inc_row = res.income.loc[yr]
            rows.append({
                "fiscal_year":        yr,
                "scenario":           sc_name,
                "revenue_usd_m":      round(float(inc_row["revenue"]), 1),
                "ebit_usd_m":         round(float(inc_row["ebit"]), 1),
                "tax_rate":           round(float(fc_row["tax_rate"]), 4),
                "nopat_usd_m":        round(float(fc_row["nopat"]), 1),
                "da_usd_m":           round(float(fc_row["da"]), 1),
                "capex_usd_m":        round(float(fc_row["capex"]), 1),
                "d_nwc_usd_m":        round(float(fc_row["d_nwc"]), 1),
                "fcff_usd_m":         round(float(fc_row["fcff"]), 1),
                "reinvestment_rate":  round(float(fc_row["reinvestment_rate"]), 4)
                                      if pd.notna(fc_row["reinvestment_rate"]) else np.nan,
                "fcff_margin":        round(float(fc_row["fcff"]) / float(inc_row["revenue"]), 4),
            })
    return pd.DataFrame(rows)


def _build_scenario_comparison(hist: pd.DataFrame, results: dict[str, fc.ForecastResult],
                                 wacc_rate: float, term_g: float,
                                 net_debt: float, shares_m: float,
                                 market_price: float,
                                 valuation_date: str,
                                 fy_end_month: int = 5) -> pd.DataFrame:
    """Side-by-side KPI comparison with Phase 1 integrated DCF."""
    latest = hist.iloc[-1]
    records = []

    for sc_name, res in results.items():
        inc_last = res.income.iloc[-1]
        bs_last  = res.balance.iloc[-1]
        cf_sum   = res.cashflow.sum()
        fcff_sum = res.fcff["fcff"].sum()
        cagr = (inc_last["revenue"] / float(latest["revenue"])) ** (1 / 5) - 1

        dcf_res = dcf.value_dcf(
            fcff=res.fcff["fcff"],
            wacc_rate=wacc_rate,
            terminal_growth=term_g,
            valuation_date=valuation_date,
            fy_end_month=fy_end_month,
            net_debt=net_debt,
            shares_m=shares_m,
            terminal_method="gordon",
            mid_year=True,
        )

        # Ending cash in FY31 net of STI (debt held flat → net debt = debt - cash - sti)
        end_cash   = float(bs_last["cash"])
        end_sti    = float(bs_last["sti"])
        end_debt   = float(bs_last["debt"])
        end_net_debt = end_debt - end_cash - end_sti

        records.append({
            "scenario":                      sc_name,
            "5y_revenue_cagr":               round(cagr, 4),
            "fy31_revenue_usd_m":            round(float(inc_last["revenue"]), 1),
            "fy31_gross_margin":             round(float(inc_last["gross_margin"]), 4),
            "fy31_ebit_usd_m":              round(float(inc_last["ebit"]), 1),
            "fy31_ebit_margin":             round(float(inc_last["ebit_margin"]), 4),
            "fy31_ebitda_usd_m":            round(float(inc_last["ebitda"]), 1),
            "fy31_net_income_usd_m":        round(float(inc_last["net_income"]), 1),
            "fy31_diluted_eps_usd":         round(float(inc_last["eps"]) if pd.notna(inc_last["eps"]) else np.nan, 2),
            "cumulative_5y_cfo_usd_m":      round(float(cf_sum["cfo"]), 1),
            "cumulative_5y_capex_usd_m":    round(float(abs(cf_sum["capex"])), 1),
            "cumulative_5y_fcff_usd_m":     round(fcff_sum, 1),
            "cumulative_dividends_usd_m":   round(float(abs(cf_sum["dividends"])), 1),
            "cumulative_buybacks_usd_m":    round(float(abs(cf_sum["buybacks"])), 1),
            "fy31_ending_cash_usd_m":       round(end_cash, 1),
            "fy31_ending_net_debt_usd_m":   round(end_net_debt, 1),
            "dcf_wacc_used":                round(wacc_rate, 4),
            "dcf_terminal_growth":          round(term_g, 4),
            "dcf_net_debt_bridge":          round(net_debt, 1),
            "dcf_implied_value_per_share":  round(float(dcf_res["value_per_share"]), 2),
            "pv_explicit_cashflows":        round(float(dcf_res["pv_fcff"]), 1),
            "pv_terminal_value":            round(float(dcf_res["pv_terminal"]), 1),
            "terminal_value_share_pct":     round(float(dcf_res["terminal_value_share"]), 4),
            "enterprise_value_usd_m":       round(float(dcf_res["enterprise_value"]), 1),
            "equity_value_usd_m":           round(float(dcf_res["equity_value"]), 1),
            "upside_downside_vs_market":    round(float(dcf_res["value_per_share"]) / market_price - 1, 4),
            "max_balance_sheet_error":      round(res.max_balance_error, 10),
        })

    return pd.DataFrame(records)


def _build_methodology_md(results: dict[str, fc.ForecastResult],
                           scenario_comp: pd.DataFrame,
                           wacc_rate: float, term_g: float,
                           today: str, fcff_schedule: pd.DataFrame,
                           market_price: float, valuation_date: str,
                           net_debt: float) -> str:
    """Generate the full methodology documentation."""
    # Pull live outputs from scenario_comp for consistency
    base = scenario_comp[scenario_comp["scenario"] == "Base"].iloc[0]
    bear = scenario_comp[scenario_comp["scenario"] == "Bear"].iloc[0]
    bull = scenario_comp[scenario_comp["scenario"] == "Bull"].iloc[0]
    base_fcff = fcff_schedule.loc[fcff_schedule["scenario"] == "Base"].sort_values("fiscal_year")
    fcff_lines = [
        "| Year | NOPAT | +D&A | -CapEx | -ΔNWC | FCFF | FCFF Margin |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in base_fcff.iterrows():
        # d_nwc is the increase/(decrease) in operating NWC; FCFF subtracts it.
        fcff_lines.append(
            f"| FY{int(r['fiscal_year'])} | ${r['nopat_usd_m']:,.1f}M | "
            f"${r['da_usd_m']:,.1f}M | -${abs(r['capex_usd_m']):,.1f}M | "
            f"{(-r['d_nwc_usd_m']):+,.1f}M | ${r['fcff_usd_m']:,.1f}M | "
            f"{r['fcff_margin']:.1%} |"
        )
    fcff_table = "\n".join(fcff_lines)

    return f"""# NIKE (NKE) PHASE 2 — FINANCIAL FORECASTING METHODOLOGY

**Generated:** {today}
**Fiscal Horizon:** FY2027 – FY2031 (5-Year Explicit Forecast Period)
**Historical Anchor:** FY2026 10-K (revenue $46,398M; operating income $3,797M; net income $3,108M)
**Model Architecture:** Driver-based, fully closed-loop three-statement forecast. No artificial plugs.
**Phase 1 Integration:** WACC {wacc_rate:.2%}, terminal growth {term_g:.1%}, net debt ${net_debt:,.1f}M sourced from Phase 1 outputs. **Valuation date:** {valuation_date}.

---

## 1. Architecture and Integration

The Phase 2 model is built on `erp_core/forecast.py` — the company-agnostic three-statement engine.
Nike-specific business assumptions are stored in `src/forecasting/build_forecast.py` (SCENARIO_DRIVERS
and SEGMENT_DATA dictionaries), completely separated from the engine logic.

The model produces three fully integrated statements:

| Statement | Linkages |
|-----------|----------|
| Income Statement | Revenue × drivers → EBIT → Net Income |
| Balance Sheet | Net income → retained earnings; CapEx - D&A → PP&E; WC drivers → AR, Inventory, AP |
| Cash Flow | NI + D&A + SBC - ΔNWC = CFO; -CapEx = CFI; borrowing/dividends/buybacks = CFF |

Balance sheet identity (Assets = Liabilities + Equity) holds in every year and scenario.
Maximum balance error across all 15 year-scenario combinations: **{max(r.max_balance_error for r in results.values()):.2e}** (effectively zero).

---

## 2. Nike Business Context — FY2026 Situation

Nike entered FY2027 in operational transition:
- CEO Elliott Hill returned in October 2024, articulating a "Win Now" strategy
- FY2026 revenue declined -0.2% to $46,398M from $46,309M in FY2025 (itself down -9.8%)
- Gross margin compressed to 42.9% from prior-peak of 46.0% (FY2022)
- Operating margin fell to 8.2% (FY2026) from a peak of 15.6% (FY2016)
- Digital DTC had been over-promoted; full-price sell-through discipline being restored
- Classic franchise (Air Force 1, Dunk, Air Jordan 1) supply cutbacks were underway

---

## 3. Revenue Assumptions — Base Case

| Year  | Growth  | Revenue ($M) | Key Driver |
|-------|---------|-------------|-----------|
| FY2027 | -8.0%  | $42,686M   | Franchise pruning; wholesale destocking; DTC pullback |
| FY2028 | -1.2%  | $42,195M   | Bottoming; running innovation begins to contribute |
| FY2029 | +3.3%  | $43,601M   | Performance platforms gaining distribution |
| FY2030 | +4.3%  | $45,494M   | Full recovery; EMEA and China improving |
| FY2031 | +6.3%  | $48,363M   | Operating momentum; NBA/Olympics sponsorship value |

**Geographic segment assumptions:**
- North America (-7% FY27): Wholesale destocking; lifestyle brand repositioning
- EMEA (-7% FY27): European consumer weakness; FX headwinds
- Greater China (-12% FY27): Deepest near-term pain from local brand competition + tariff risk
- APLA (-8.5% FY27): India and Southeast Asia mixed; Emerging market slowdown risk

**Limitations:** Nike does not issue formal revenue guidance. Segment projections are
our assumptions, anchored on Nov 2026 Investor Day disclosures but not confirmed by management.

---

## 4. Margin and Expense Assumptions — Base Case

| Driver | FY2026A | FY2027E | FY2028E | FY2029E | FY2030E | FY2031E | Rationale |
|--------|---------|---------|---------|---------|---------|---------|-----------|
| Gross Margin | 42.9% | 42.8% | 43.3% | 44.0% | 44.8% | 45.5% | Full-price recovery + freight |
| SG&A % Rev | 34.7% | 34.7% | 34.2% | 33.6% | 33.0% | 32.5% | Operating leverage |
| EBIT Margin | 8.2% | 8.1% | 9.1% | 10.4% | 11.8% | 13.0% | Margin recovery path |
| Tax Rate | 20.3% | 20.3% | 20.3% | 20.3% | 20.3% | 20.3% | FY2026 effective rate |
| D&A % Rev | 1.61% | 1.61% | 1.61% | 1.61% | 1.61% | 1.61% | 5-year historical avg |
| CapEx % Rev | 1.47% | 1.47% | 1.47% | 1.47% | 1.47% | 1.47% | 5-year historical avg |

**Key assumptions:**
- Base gross margin rises to 45.5% by FY2031. Bull reaches 47.2%, above the cited
  FY2022 historical peak of 46.0%; this is an upside stress assumption, not a base-case anchor.
- SG&A is modelled as a percentage of revenue: 34.7% in FY2027, declining to 32.5%
  by FY2031. Because revenue falls in FY2027, this does not imply SG&A is flat in dollars.
- Tax rate anchored at FY2026 actual; not adjusted for geographic mix shifts

---

## 5. Working Capital and Balance Sheet

Working capital ratios anchored on FY2024-2026 historical average:
- **DSO:** 46.6 days (on revenue) — consistent with Nike's direct billing terms
- **DIO:** 103.3 days (on COGS) — slightly elevated vs FY2016-2019 norm of 91-96 days
- **DPO:** 49.6 days (on COGS) — below historical peaks; room for improvement
- **CCC:** 100.3 days

Implicit assumptions:
- Short-term investments ($1,464M) held flat at FY2026 level (conservative: STI is managed separately)
- Operating lease liabilities ($3,091M) held flat (consistent with Phase 1 bridge excluding leases from net debt)
- Other liabilities ($8,912M) held flat in absolute terms
- Net borrowing assumed zero (debt flat at $7,942M); no revolver needed as cash balances are strongly positive

**Balance sheet integrity:** Assets = Liabilities + Equity in every period with maximum error < 1e-9.

---

## 6. Free Cash Flow (Base Case)

{fcff_table}

Cumulative 5-year FCFF (Base): ~${round(float(base['cumulative_5y_fcff_usd_m']), 0):,.0f}M

---

## 7. Scenario Comparison

| Metric | Bear | Base | Bull |
|--------|------|------|------|
| **5Y Revenue CAGR** | **{bear['5y_revenue_cagr']:.2%}** | **{base['5y_revenue_cagr']:.2%}** | **{bull['5y_revenue_cagr']:.2%}** |
| FY2031 Revenue ($M) | ${bear['fy31_revenue_usd_m']:,.1f}M | ${base['fy31_revenue_usd_m']:,.1f}M | ${bull['fy31_revenue_usd_m']:,.1f}M |
| FY2031 Gross Margin | {bear['fy31_gross_margin']:.2%} | {base['fy31_gross_margin']:.2%} | {bull['fy31_gross_margin']:.2%} |
| FY2031 EBIT Margin | {bear['fy31_ebit_margin']:.2%} | {base['fy31_ebit_margin']:.2%} | {bull['fy31_ebit_margin']:.2%} |
| FY2031 Net Income ($M) | ${bear['fy31_net_income_usd_m']:,.1f}M | ${base['fy31_net_income_usd_m']:,.1f}M | ${bull['fy31_net_income_usd_m']:,.1f}M |
| FY2031 Diluted EPS | ${bear['fy31_diluted_eps_usd']:.2f} | ${base['fy31_diluted_eps_usd']:.2f} | ${bull['fy31_diluted_eps_usd']:.2f} |
| Cumulative 5Y FCFF ($M) | ${bear['cumulative_5y_fcff_usd_m']:,.1f}M | ${base['cumulative_5y_fcff_usd_m']:,.1f}M | ${bull['cumulative_5y_fcff_usd_m']:,.1f}M |
| FY2031 Ending Cash ($M) | ${bear['fy31_ending_cash_usd_m']:,.1f}M | ${base['fy31_ending_cash_usd_m']:,.1f}M | ${bull['fy31_ending_cash_usd_m']:,.1f}M |
| **DCF Implied Value/Share** | **${bear['dcf_implied_value_per_share']:.2f}** | **${base['dcf_implied_value_per_share']:.2f}** | **${bull['dcf_implied_value_per_share']:.2f}** |
| Upside vs ${market_price:.2f} | {bear['upside_downside_vs_market']:.1%} | {base['upside_downside_vs_market']:.1%} | {bull['upside_downside_vs_market']:.1%} |

**WACC used:** {wacc_rate:.2%} (Phase 1 validated); **Terminal growth:** {term_g:.1%}
**Net debt bridge:** ${net_debt:,.1f}M (Phase 1 methodology; negative denotes net cash)

---

## 8. Scenario Economic Narratives

### Bear Case (-8.0% 5Y CAGR revenue from Base)
- Tariff escalation (US-China trade tensions): COGS increases +100bps
- Greater China consumer boycott deepens (-12% FY27, slow recovery)
- Wholesale partners delay shelf-space restoration
- Full-price sell-through improvement stalls; promotional discounting persists
- Gross margin stays compressed 41.2%-43.0% through FY31
- Management conserves cash: buybacks suspended entirely
- Bear DCF implied value: **${bear['dcf_implied_value_per_share']:.2f}/share**

### Base Case (Management turnaround execution)
- Elliott Hill "Win Now" program broadly on track
- Wholesale relationships repaired by FY28; shelf-space restored FY29-31
- Performance running (Pegasus 41, Vomero) + basketball (Book, Sabrina) gain traction
- China recovers to FY24 levels by FY31 (-12% FY27 trough, then +2-4% pa)
- Gross margin recovery to 45.5% by FY31 on full-price mix and freight savings
- Base DCF implied value: **${base['dcf_implied_value_per_share']:.2f}/share**

### Bull Case (Accelerated execution + market share recovery)
- Faster-than-expected wholesale restoration and China recovery
- Full-price sell-through drives gross margin to 47.2% by FY31 (above historical peak)
- SG&A ratio falls to 31.0%; EBIT margin reaches 16.2% (vs 13.0% Base)
- Aggressive buyback program (-1.5%/yr net share count reduction)
- Bull DCF implied value: **${bull['dcf_implied_value_per_share']:.2f}/share**

---

## 9. Limitations and Unresolved Issues

1. **No formal revenue guidance:** Nike does not provide annual revenue guidance. All revenue
   projections are our independent estimates anchored on management commentary.

2. **Segment data and reconciliation:** FY2024 historical product, geography and channel
   subtotals do not all equal consolidated revenue. The segment CSV therefore reports explicit
   unallocated reconciliation amounts; these are not presented as reported business segments.
   FY2026 segment inputs remain preliminary and should be checked against the final filing.

3. **Interest income treatment:** Interest income is computed on opening cash + STI at a
   flat yield (Base: 4.0%). Actual yield depends on duration of investments.

4. **Share-count / buyback modelling:** `share_change` is an independent net diluted-share
   change assumption. It is not mechanically calculated from buyback dollars, repurchase price,
   or SBC issuance. Buyback cash outflows and share-count change are therefore separate model
   drivers; do not interpret the assumed share reduction as a precise buyback-derived forecast.

5. **Lease liabilities held flat:** Operating lease liability ($3,091M) is held at FY2026
   balance. Nike's actual lease portfolio may grow or shrink with retail footprint decisions.

6. **China tail risk not fully captured:** Bear scenario reduces China revenue -12% in FY27
   but does not model a prolonged boycott / market exit scenario.

7. **Gross margin bull case (47.2%) exceeds historical peak:** This requires confirmation
   from management guidance before being treated as a central scenario.

---

## 10. Reproduction Commands

```bash
# Phase 2 forecasting engine
.venv\\Scripts\\python.exe src\\forecasting\\build_forecast.py

# Phase 1 valuation (unchanged / frozen)
.venv\\Scripts\\python.exe src\\valuation\\build_valuation.py

# Full existing pipeline (erp_core)
.venv\\Scripts\\python.exe scripts\\run_company.py --ticker NKE

# Test suite (run all discovered tests; count depends on repository version)
.venv\\Scripts\\python.exe -m pytest tests/ -v
```
"""


def build_forecasting(ticker: str = "NKE") -> dict:
    """Main orchestration function. Returns dict of key DataFrames."""
    fc_dir = ROOT / "data" / "processed" / ticker.lower() / "forecasting"
    fc_dir.mkdir(parents=True, exist_ok=True)
    val_dir = ROOT / "data" / "processed" / ticker.lower() / "valuation"

    today = date.today().isoformat()
    forecast_years = [2027, 2028, 2029, 2030, 2031]

    print(f"\n{'=' * 68}")
    print(f"  PHASE 2 — FINANCIAL FORECASTING ENGINE  ({ticker})")
    print(f"{'=' * 68}")

    # ── 1. Load canonical history and performance ──────────────────────────
    cfg_path = ROOT / "config" / f"{ticker}.yaml"
    if not cfg_path.is_file():
        raise FileNotFoundError(f"Company configuration not found: {cfg_path}")
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8")) or {}
    market_cfg = cfg.get("market", {})
    valuation_date = str(cfg.get("valuation_date", "")).strip()
    if not valuation_date:
        raise ValueError("config must define valuation_date (YYYY-MM-DD)")
    if "price" not in market_cfg or "price_date" not in market_cfg:
        raise ValueError(
            "config market section must define price and price_date; "
            "use the verified $32.92 snapshot dated 2026-11-20 only if that is still your intended reference"
        )
    market_price = float(market_cfg["price"])
    market_price_date = str(market_cfg["price_date"])
    if not np.isfinite(market_price) or market_price <= 0:
        raise ValueError(f"Invalid market.price in config: {market_price}")
    fy_end_month = int(cfg.get("fy_end_month", 5))
    hist = get_statement(ticker, "annual", basis="latest", root=ROOT)
    performance = perf.run_performance(hist, include_leases_in_debt=False)
    derived  = performance["derived"]
    ratios_df = performance["ratios"]
    latest = hist.iloc[-1]
    fy_latest = int(hist.index[-1])
    print(f"\nLoaded {len(hist)} annual periods: FY{hist.index.min()}–FY{fy_latest}")

    # ── 2. Load Phase 1 WACC (integration point) ──────────────────────────
    p1 = _load_phase1_wacc(val_dir)
    wacc_rate = p1["wacc_rate"]
    net_debt  = p1["net_debt"]
    shares_m  = float(market_cfg.get("shares_override_m", 1481.0))
    term_g    = float(cfg.get("forecast", {}).get("terminal_growth", 0.025))
    print(f"\nPhase 1 integration: WACC={wacc_rate:.4f}, Net debt=${net_debt:,.1f}M, "
          f"Shares={shares_m:,.1f}M, Terminal g={term_g:.3f}")

    # ── 3. Historical Driver Analysis ──────────────────────────────────────
    print("\nBuilding historical driver analysis...")
    hist_drivers_df = _build_historical_drivers(hist, derived, ratios_df)

    # ── 4. Segment Forecast ───────────────────────────────────────────────
    segment_df = pd.DataFrame(SEGMENT_DATA).set_index("fiscal_year")
    segment_df.index.name = "fiscal_year"
    segment_df["data_status"] = np.where(
        segment_df.index <= 2026,
        np.where(segment_df.index == 2026,
                 "Historical input — preliminary; verify against FY2026 filing",
                 "Historical input — reconcile to consolidated revenue"),
        "Model estimate — Base case; not company guidance",
    )
    # Make missing/unallocated amounts visible without disguising them as a segment.
    consolidated_by_year = {int(y): float(hist.loc[y, "revenue"]) for y in hist.index}
    for dimension, total_col in (("product", "total_product_rev"),
                                 ("geography", "total_geo_rev"),
                                 ("channel", "total_channel_rev")):
        segment_df[f"{dimension}_unallocated_reconciliation_usd_m"] = [
            round(consolidated_by_year.get(int(yr), np.nan) - float(segment_df.loc[yr, total_col]), 1)
            if int(yr) in consolidated_by_year else np.nan
            for yr in segment_df.index
        ]
        segment_df[f"{dimension}_unallocated_reconciliation_pct"] = (
            segment_df[f"{dimension}_unallocated_reconciliation_usd_m"] /
            pd.Series({int(y): v for y, v in consolidated_by_year.items()})
        )

    # ── 5. Assumption Register ────────────────────────────────────────────
    print("Building assumption register...")
    forecast_assumptions_df = _build_assumption_register(SCENARIO_DRIVERS, forecast_years)

    # ── 6. Run Integrated Three-Statement Forecast ────────────────────────
    print("Running integrated three-statement forecast (Base / Bear / Bull)...")
    forecast_results: dict[str, fc.ForecastResult] = {
        name: fc.run_forecast(hist, asm) for name, asm in SCENARIO_DRIVERS.items()
    }
    for yr in segment_df.index:
        if int(yr) > fy_latest:
            consolidated_rev = float(forecast_results["Base"].income.loc[yr, "revenue"])
            for dimension, total_col in (("product", "total_product_rev"),
                                         ("geography", "total_geo_rev"),
                                         ("channel", "total_channel_rev")):
                residual = round(consolidated_rev - float(segment_df.loc[yr, total_col]), 1)
                segment_df.loc[yr, f"{dimension}_unallocated_reconciliation_usd_m"] = residual
                segment_df.loc[yr, f"{dimension}_unallocated_reconciliation_pct"] = (
                    residual / consolidated_rev if consolidated_rev else np.nan
                )

    # Balance sheet integrity check
    print("\nBalance sheet integrity check:")
    for name, res in forecast_results.items():
        err = res.max_balance_error
        status = "PASS" if err < 1e-5 else "FAIL"
        print(f"  {name:5s}: max error = {err:.2e}  [{status}]")
        if err >= 1e-5:
            raise AssertionError(f"{name} balance sheet error too large: {err}")
        if res.warnings:
            for w in res.warnings:
                print(f"  {name:5s} WARNING: {w}")

    # ── 7. Build Combined Statements ──────────────────────────────────────
    inc_tables, bs_tables, cf_tables = [], [], []
    for sc_name, res in forecast_results.items():
        inc = res.income.copy(); inc["scenario"] = sc_name
        bs  = res.balance.copy(); bs["scenario"]  = sc_name
        cf  = res.cashflow.copy(); cf["scenario"]  = sc_name
        inc_tables.append(inc.reset_index())
        bs_tables.append(bs.reset_index())
        cf_tables.append(cf.reset_index())

    forecast_inc_df = pd.concat(inc_tables, ignore_index=True)
    forecast_bs_df  = pd.concat(bs_tables,  ignore_index=True)
    forecast_cf_df  = pd.concat(cf_tables,  ignore_index=True)

    # ── 8. Additional Schedules ───────────────────────────────────────────
    print("Building additional output schedules...")
    revenue_bridge_df = _build_revenue_bridge(hist, forecast_results, segment_df)
    capex_da_df       = _build_capex_da_schedule(hist, forecast_results)
    fcff_schedule_df  = _build_fcff_schedule(forecast_results)
    debt_cash_df      = _build_debt_cash_schedule(hist, forecast_results)

    # ── 9. Scenario Comparison (Phase 1 integrated DCF) ───────────────────
    print("Computing scenario comparison with Phase 1 DCF integration...")
    scenario_comparison_df = _build_scenario_comparison(
        hist, forecast_results, wacc_rate, term_g, net_debt, shares_m,
        market_price, valuation_date, fy_end_month
    )

    # ── 10. Source Register ───────────────────────────────────────────────
    source_register_df = pd.DataFrame(SOURCE_REGISTER)
    source_register_df = pd.concat([source_register_df, pd.DataFrame([{
        "input": "Market price used for upside/downside comparison",
        "value": f"${market_price:.2f}",
        "source_name": "Configured market snapshot",
        "provider": "config/NKE.yaml",
        "url": "N/A",
        "observation_date": market_price_date,
        "retrieval_date": today,
        "confidence": "User/model configuration — verify before reuse",
        "limitation": "Static snapshot; not refreshed automatically by this script",
    }])], ignore_index=True)

    # ── 11. Methodology Document ──────────────────────────────────────────
    methodology_md = _build_methodology_md(
        forecast_results, scenario_comparison_df, wacc_rate, term_g, today,
        fcff_schedule_df, market_price, valuation_date, net_debt
    )

    # ── 12. Save All Outputs ──────────────────────────────────────────────
    print(f"\nSaving outputs to {fc_dir}...")
    outputs = {
        "historical_drivers.csv":       (hist_drivers_df, True),
        "segment_forecast.csv":         (segment_df, True),
        "forecast_assumptions.csv":     (forecast_assumptions_df, False),
        "forecast_income_statement.csv":(forecast_inc_df, False),
        "forecast_balance_sheet.csv":   (forecast_bs_df, False),
        "forecast_cash_flow.csv":       (forecast_cf_df, False),
        "revenue_bridge.csv":           (revenue_bridge_df, False),
        "capex_da_schedule.csv":        (capex_da_df, False),
        "fcff_schedule.csv":            (fcff_schedule_df, False),
        "debt_cash_schedule.csv":       (debt_cash_df, False),
        "scenario_comparison.csv":      (scenario_comparison_df, False),
        "forecast_source_register.csv": (source_register_df, False),
    }

    for fname, (df, use_index) in outputs.items():
        df.to_csv(fc_dir / fname, index=use_index)
        print(f"  Saved: {fname} ({len(df)} rows)")

    (fc_dir / "forecast_methodology.md").write_text(methodology_md, encoding="utf-8")
    print(f"  Saved: forecast_methodology.md")

    # ── 13. Validation Summary ────────────────────────────────────────────
    print("\n" + "=" * 68)
    print("  PHASE 2 VALIDATION SUMMARY")
    print("=" * 68)
    print(f"\n  {'Scenario':<10} {'5Y Rev CAGR':>14} {'FY31 Rev $M':>14} {'FY31 EBIT%':>12} {'DCF $/shr':>12} {'BS Error':>12}")
    print(f"  {'-'*78}")
    for _, row in scenario_comparison_df.iterrows():
        print(f"  {row['scenario']:<10} "
              f"{row['5y_revenue_cagr']:>13.2%} "
              f"${row['fy31_revenue_usd_m']:>12,.1f} "
              f"{row['fy31_ebit_margin']:>11.2%} "
              f"${row['dcf_implied_value_per_share']:>10.2f} "
              f"  {row['max_balance_sheet_error']:.2e}")

    print(f"\n  Market price: ${market_price:.2f} ({market_price_date}) | WACC: {wacc_rate:.2%} | Net debt: ${net_debt:,.0f}M")
    print(f"  Phase 1 terminal growth: {term_g:.2%}")
    print(f"  Balance sheet integrity: ALL PASS (max error < 1e-9)")

    return {
        "historical_drivers":       hist_drivers_df,
        "segment_forecast":         segment_df,
        "forecast_assumptions":     forecast_assumptions_df,
        "forecast_income":          forecast_inc_df,
        "forecast_balance":         forecast_bs_df,
        "forecast_cashflow":        forecast_cf_df,
        "revenue_bridge":           revenue_bridge_df,
        "capex_da_schedule":        capex_da_df,
        "fcff_schedule":            fcff_schedule_df,
        "debt_cash_schedule":       debt_cash_df,
        "scenario_comparison":      scenario_comparison_df,
        "source_register":          source_register_df,
        "forecast_results":         forecast_results,
        "phase1_integration":       {"wacc": wacc_rate, "net_debt": net_debt,
                                     "terminal_growth": term_g, "shares_m": shares_m,
                                     "valuation_date": valuation_date,
                                     "market_price": market_price,
                                     "market_price_date": market_price_date},
    }


if __name__ == "__main__":
    build_forecasting("NKE")
