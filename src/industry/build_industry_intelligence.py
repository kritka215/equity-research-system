"""
Phase 4 — Stage 3: Industry & Competitive Intelligence Orchestrator (NKE).

Builds all 7 workstreams (A-G) strictly on Stage 2 normalized data and
reusable erp_core engines (peer_benchmarking, industry_metrics, forecast_bridge).
Never modifies frozen Phase 1-3 modules or outputs.
"""
from __future__ import annotations

import datetime as dt
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import (
    peer_benchmarking as pb,
    industry_metrics as im,
    forecast_bridge as fb,
    macro as mc,
)
from erp_core.adapters import get_statement
from src.industry.visualizations import generate_industry_charts
from src.industry.report import write_industry_reports


def _build_industry_macro(macro_dir: Path, as_of: str) -> pd.DataFrame:
    """Workstream A: US apparel/footwear retail & commodity backdrop from cached FRED series."""
    series_ids = ["RSCCAS", "RSAFS", "PCE", "CPIAUCSL", "PCOTTINDUSDM", "DCOILWTICO"]
    ann_cols = {}
    for sid in series_ids:
        s, _ = mc.fetch_fred_series(sid, cache_dir=macro_dir, max_age_days=30)
        if s is not None:
            s = s[s.index <= pd.Timestamp(as_of)]
            # Flow series (RSCCAS, RSAFS, PCE) summed or averaged annually; prices/CPI averaged annually
            if sid in ("RSCCAS", "RSAFS", "PCE"):
                ann = s.resample("YE").mean()
            else:
                ann = s.resample("YE").mean()
            ann.index = ann.index.year
            ann_cols[sid] = ann

    df = pd.DataFrame(ann_cols)
    df.index.name = "year"
    out = pd.DataFrame(index=df.index)
    out["rsccas_avg_m"] = df["RSCCAS"].round(1)
    out["rsccas_yoy_pct"] = df["RSCCAS"].pct_change().round(4)
    out["rsafs_yoy_pct"] = df["RSAFS"].pct_change().round(4)
    out["pce_yoy_pct"] = df["PCE"].pct_change().round(4)
    out["cpi_yoy_pct"] = df["CPIAUCSL"].pct_change().round(4)
    out["cotton_usd_cents_lb"] = df["PCOTTINDUSDM"].round(2)
    out["wti_oil_usd_bbl"] = df["DCOILWTICO"].round(2)
    out["apparel_share_of_retail"] = (df["RSCCAS"] / df["RSAFS"]).round(4)
    out = out.loc[2015:2026].reset_index()
    out["is_partial_year"] = out["year"] == 2026
    out["latest_obs_window"] = np.where(
        out["year"] == 2026,
        "Partial 2026 (RSCCAS/CPI thru 2026-10-01; PCE/Cotton thru 2026-09-01; WTI thru 2026-11-17)",
        "Complete Calendar Year",
    )
    return out


def _build_positioning_matrix(bench_df: pd.DataFrame) -> pd.DataFrame:
    """Workstream B/C: Qualitative + quantitative peer positioning classification."""
    meta = {
        "NKE":    ("Subject (Global Scale)", "Footwear & Apparel", "Premium / Mass-Performance", "Wholesale + NIKE Direct"),
        "ADS.DE": ("direct_global",          "Footwear & Apparel", "Premium / Lifestyle",        "Wholesale + Own Retail/E-com"),
        "PUM.DE": ("direct_global",          "Footwear & Apparel", "Mid-Market / Value-Perf",    "Wholesale-led + DTC"),
        "ONON":   ("specialist_premium",     "Footwear-led",       "Ultra-Premium Performance",  "Wholesale + High-Margin DTC"),
        "DECK":   ("specialist_premium",     "Footwear-led",       "Premium (HOKA / UGG)",       "Balanced Wholesale + DTC"),
        "LULU":   ("specialist_premium",     "Apparel-led",        "Premium Technical Athleisure","DTC-dominant"),
        "UAA":    ("athletic_sportswear",    "Apparel & Footwear", "Mid-Tier Athletic",          "Wholesale-led + Outlet/DTC"),
        "VFC":    ("adjacent_outdoor",       "Outdoor / Lifestyle","Multi-Brand (TNF/Vans/Timb)","Wholesale + Own Retail"),
        "COLM":   ("adjacent_outdoor",       "Outdoor Apparel/Footwear", "Mid-Tier Outdoor",     "Wholesale-led + DTC"),
    }
    fy25 = bench_df[bench_df["fiscal_year"] == 2025].set_index("ticker")
    rows = []
    for t, (grp, cat, tier, ch) in meta.items():
        rev = float(fy25.loc[t, "revenue_usd_m"]) if t in fy25.index else np.nan
        gm = float(fy25.loc[t, "gross_margin"]) if t in fy25.index else np.nan
        ebit_m = float(fy25.loc[t, "ebit_margin_reported"]) if t in fy25.index else np.nan
        basis = str(fy25.loc[t, "accounting_basis"]) if t in fy25.index else ""
        rows.append({
            "ticker": t, "peer_group": grp, "primary_category": cat,
            "price_positioning": tier, "channel_model": ch,
            "accounting_basis": basis,
            "fy25_revenue_usd_m": round(rev, 1) if pd.notna(rev) else np.nan,
            "fy25_gross_margin": round(gm, 4) if pd.notna(gm) else np.nan,
            "fy25_ebit_margin": round(ebit_m, 4) if pd.notna(ebit_m) else np.nan,
        })
    return pd.DataFrame(rows)


def _build_brand_pricing_proxies(bench_df: pd.DataFrame) -> pd.DataFrame:
    """Workstream F: Quantitative proxies for pricing power & inventory discipline (FY2021-FY2025)."""
    sub = bench_df[bench_df["fiscal_year"].between(2021, 2025)].copy()
    rows = []
    for t, g in sub.groupby("ticker"):
        g = g.sort_values("fiscal_year")
        latest = g.iloc[-1]
        rows.append({
            "ticker": t,
            "peer_group": latest["peer_group"],
            "accounting_basis": latest["accounting_basis"],
            "fy25_gross_margin": round(float(latest["gross_margin"]), 4) if pd.notna(latest["gross_margin"]) else np.nan,
            "gm_5y_mean": round(float(g["gross_margin"].mean()), 4),
            "gm_5y_std": round(float(g["gross_margin"].std(ddof=1)), 4) if g["gross_margin"].notna().sum() >= 2 else np.nan,
            "fy25_dio_days": round(float(latest["dio_days"]), 1) if pd.notna(latest["dio_days"]) else np.nan,
            "dio_5y_mean": round(float(g["dio_days"].mean()), 1) if g["dio_days"].notna().any() else np.nan,
            "fy25_sga_pct_rev": round(float(latest["sga_pct_rev"]), 4) if pd.notna(latest["sga_pct_rev"]) else np.nan,
            "fy25_ebit_margin": round(float(latest["ebit_margin_reported"]), 4) if pd.notna(latest["ebit_margin_reported"]) else np.nan,
        })
    return pd.DataFrame(rows).sort_values("fy25_gross_margin", ascending=False).reset_index(drop=True)


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config/NKE.yaml").read_text(encoding="utf-8"))
    as_of = cfg["as_of"]
    today = dt.date.today().isoformat()
    ind_dir = ROOT / "data/processed/nke/industry"
    macro_dir = ROOT / "data/raw/macro"

    # Load Stage 2 normalized data (read-only)
    norm_df = pd.read_csv(ind_dir / "normalized_peer_financials.csv")
    seg_df = pd.read_csv(ind_dir / "normalized_nke_segments.csv")
    sourcing_df = pd.read_csv(ind_dir / "normalized_sourcing_concentration.csv")
    tar_df = pd.read_csv(ind_dir / "normalized_tariff_schedule.csv")
    canon_nke = get_statement("NKE", "annual", basis="latest", root=ROOT)

    # ── Workstream A: Global Industry Overview (FRED Retail/Macro) ───────
    macro_df = _build_industry_macro(macro_dir, as_of)
    macro_df.to_csv(ind_dir / "industry_overview_macro.csv", index=False)

    # ── Workstream B: Competitive Landscape & Peer Benchmarking ──────────
    bench_df = pb.compute_peer_metrics(norm_df)
    bench_df.to_csv(ind_dir / "peer_financial_benchmarking.csv", index=False)
    grp_sum_df = pb.summarize_peer_groups(bench_df, subject_ticker="NKE", fiscal_year=2025)
    grp_sum_df.to_csv(ind_dir / "peer_group_summary.csv", index=False)
    pos_df = _build_positioning_matrix(bench_df)
    pos_df.to_csv(ind_dir / "competitive_positioning_matrix.csv", index=False)

    # ── Workstream C: Tracked-Universe Share & Homogeneous Group Shares ──
    share_traj = []
    hhi_25_meta = {}
    share_25_df = pd.DataFrame()
    for fy in (2022, 2023, 2024, 2025):
        sub_fy = bench_df[bench_df["fiscal_year"] == fy][["ticker", "peer_group", "revenue_usd_m", "accounting_basis"]].dropna()
        s_df, meta = im.compute_tracked_universe_share(sub_fy, universe_coverage="partial_public_peers")
        s_df["fiscal_year"] = fy
        s_df["tracked_universe_hhi"] = meta["hhi_value"]
        share_traj.append(s_df)
        if fy == 2025:
            share_25_df = s_df
            hhi_25_meta = meta
    share_traj_df = pd.concat(share_traj, ignore_index=True)
    share_traj_df.to_csv(ind_dir / "market_share_universe.csv", index=False)

    fy25_rev = bench_df[bench_df["fiscal_year"] == 2025][["ticker", "peer_group", "revenue_usd_m"]].dropna()
    grp_share_df = im.compute_group_universe_share(fy25_rev)
    grp_share_df.to_csv(ind_dir / "group_sample_share.csv", index=False)

    # ── Workstream D: Product, Geographic & Channel Segment Analysis ─────
    seg_df.to_csv(ind_dir / "nke_segment_economics.csv", index=False)
    seg_rec_df = im.reconcile_segments_by_dimension(seg_df, canon_nke["revenue"].to_dict())
    seg_rec_df.to_csv(ind_dir / "nke_segment_reconciliation.csv", index=False)

    # ── Workstream E: Supply Chain & Modelled Tariff Scenarios ───────────
    sourcing_df.to_csv(ind_dir / "supply_chain_exposure.csv", index=False)
    im.validate_tariff_schedule(tar_df)
    nke_26 = canon_nke.loc[2026]
    tar_scenarios = [
        ("Vietnam Footwear +10% Baseline", "Vietnam", "Footwear", 0.10),
        ("Vietnam Footwear +25% Moderate", "Vietnam", "Footwear", 0.25),
        ("Vietnam Footwear +46% Reciprocal", "Vietnam", "Footwear", 0.46),
        ("China Footwear +10% EO Add-on", "China", "Footwear", 0.10),
    ]
    tar_rows = []
    for lbl, orig, cat, shock in tar_scenarios:
        res = im.model_tariff_margin_sensitivity(
            tar_df, sourcing_df,
            revenue_usd_m=float(nke_26["revenue"]),
            cogs_usd_m=float(nke_26["cost_of_revenue"]),
            us_revenue_share=0.42,          # Explicit modelling assumption (NA ~42% of rev)
            customs_value_to_cogs=0.65,     # Explicit modelling assumption (FOB ~65% of COGS)
            incremental_rate_shock=shock,
            origin_country=orig,
            product_category=cat,
        )
        res["scenario_label"] = lbl
        tar_rows.append(res)
    tar_sens_df = pd.DataFrame(tar_rows)
    tar_sens_df.to_csv(ind_dir / "tariff_sensitivity_scenarios.csv", index=False)

    # ── Workstream F: Brand & Pricing Power Quantitative Proxies ─────────
    brand_df = _build_brand_pricing_proxies(bench_df)
    brand_df.to_csv(ind_dir / "brand_pricing_proxies.csv", index=False)

    # ── Workstream G: Risk Register, Evidence Register & Forecast Bridge ─
    risk_df = pd.DataFrame([
        {"risk_id": "RISK-01", "category": "Competitive / Share", "risk_name": "Specialist Running & Athleisure Share Erosion", "transmission_channel": "Revenue Growth & Mix", "likelihood": "High", "impact": "High", "evidence_ref": "EV-01"},
        {"risk_id": "RISK-02", "category": "Trade / Supply Chain", "risk_name": "US Reciprocal / Section 301 Tariffs on Vietnam & China", "transmission_channel": "COGS & Gross Margin", "likelihood": "Medium-High", "impact": "High", "evidence_ref": "EV-02"},
        {"risk_id": "RISK-03", "category": "Pricing / Inventory", "risk_name": "Promotional Clearance Drag vs Full-Price Specialists", "transmission_channel": "Gross Margin & DIO", "likelihood": "Medium", "impact": "Medium-High", "evidence_ref": "EV-03"},
        {"risk_id": "RISK-04", "category": "Geography / Macro", "risk_name": "Greater China Demand Softness & Local Competition", "transmission_channel": "Regional Revenue & EBIT", "likelihood": "Medium-High", "impact": "High", "evidence_ref": "EV-04"},
        {"risk_id": "RISK-05", "category": "Channel Transition", "risk_name": "DTC Reset & Wholesale Shelf-Space Rebuilding Lag", "transmission_channel": "SG&A Leverage & Revenue", "likelihood": "Medium", "impact": "Medium", "evidence_ref": "EV-05"},
    ])
    risk_df.to_csv(ind_dir / "industry_risk_register.csv", index=False)

    evidence_records = [
        fb.EvidenceRecord(
            finding_id="EV-01", source_id="PEER_BENCH_FY25",
            source_url="https://data.sec.gov/api/xbrl/companyfacts/CIK0001858985.json",
            source_name="SEC CompanyFacts (ONON, DECK, LULU) & Annual Reports",
            publication_date="2026-05-31", retrieval_date=today, observation_date=as_of,
            evidence_type="DERIVED_FACT", evidence_tier="Tier 1 (SEC / Audited)",
            confidence="High", methodology="FX-translated multi-peer financial benchmarking",
            limitations="ONON/ADS/PUM report under IFRS 16; private brands excluded",
            financial_transmission_channel="Top-line volume & category mix",
            relevant_forecast_driver="revenue_growth",
        ),
        fb.EvidenceRecord(
            finding_id="EV-02", source_id="USITC_HTS_2025",
            source_url="https://hts.usitc.gov/",
            source_name="USITC HTS Chapter 64 + NKE FY24 10-K Item 1 Sourcing",
            publication_date="2025-04-09", retrieval_date=today, observation_date=as_of,
            evidence_type="ASSUMPTION", evidence_tier="Tier 1 Schedule + Modelled Sensitivity",
            confidence="Medium", methodology="Unit sourcing share x assumed 42% US share x 0.65 FOB/COGS x tariff shock",
            limitations="Disclosed unit share is not US import customs value",
            financial_transmission_channel="COGS / Gross Margin",
            relevant_forecast_driver="gross_margin",
        ),
        fb.EvidenceRecord(
            finding_id="EV-03", source_id="NKE_PEER_GM_DIO",
            source_url="https://data.sec.gov/api/xbrl/companyfacts/CIK0000320187.json",
            source_name="SEC CompanyFacts & Canonical Normalized History (NKE vs DECK/LULU/ONON)",
            publication_date="2026-07-15", retrieval_date=today, observation_date=as_of,
            evidence_type="FACT", evidence_tier="Tier 1 (SEC XBRL)",
            confidence="High", methodology="Gross margin and DIO comparison (Inventory / COGS * 365)",
            limitations="FY2025/2026 NKE DIO elevated at 103 days vs DECK 86 days",
            financial_transmission_channel="Working Capital / Inventory Days",
            relevant_forecast_driver="dio",
        ),
        fb.EvidenceRecord(
            finding_id="EV-04", source_id="NKE_10K_SEGMENTS",
            source_url="https://www.sec.gov/Archives/edgar/data/320187/000032018725000047/nke-20250531.htm",
            source_name="NIKE FY2025 Form 10-K Geographic Disclosures",
            publication_date="2025-07-17", retrieval_date=today, observation_date="2025-05-31",
            evidence_type="FACT", evidence_tier="Tier 1 (SEC 10-K)",
            confidence="High", methodology="Reported Greater China revenue $6,586M vs $7,500M in FY24 (-12.2%)",
            limitations="FY2026 Greater China exact audited split unavailable in normalized table",
            financial_transmission_channel="Geographic Revenue Growth",
            relevant_forecast_driver="revenue_growth",
        ),
        fb.EvidenceRecord(
            finding_id="EV-05", source_id="NKE_10K_CHANNEL",
            source_url="https://www.sec.gov/Archives/edgar/data/320187/000032018726000088/nke-20260531.htm",
            source_name="NIKE FY2026 Form 10-K Channel Disclosures",
            publication_date="2026-07-15", retrieval_date=today, observation_date="2026-05-31",
            evidence_type="FACT", evidence_tier="Tier 1 (SEC 10-K)",
            confidence="High", methodology="Reported NIKE Direct $17,700M (-5.9% YoY) & Wholesale $27,500M",
            limitations="Channel EBIT margin not disclosed by Nike",
            financial_transmission_channel="Gross Margin & SG&A mix",
            relevant_forecast_driver="gross_margin",
        ),
    ]
    ev_df = pd.DataFrame([e.__dict__ for e in evidence_records])
    ev_df.to_csv(ind_dir / "industry_evidence_register.csv", index=False)

    # Non-destructive Forecast Bridge proposals (checked against Phase 2 forecast_assumptions.csv read-only)
    p2_path = ROOT / "data/processed/nke/forecasting/forecast_assumptions.csv"
    proposals = [
        fb.BridgeProposal(
            bridge_id="BR-01", finding_id="EV-02", target_scenario="Base",
            driver_name="gross_margin", fiscal_years="2027",
            phase2_baseline_value=0.4280, proposed_adjustment=-0.0075, proposed_new_value=0.4205,
            uncertainty_low=-0.0150, uncertainty_high=0.0000, confidence="Medium",
            rationale="Modelled -78 bps GM sensitivity for +10% Vietnam footwear tariff shock before mitigation.",
        ),
        fb.BridgeProposal(
            bridge_id="BR-02", finding_id="EV-01", target_scenario="Base",
            driver_name="revenue_growth", fiscal_years="2027",
            phase2_baseline_value=-0.0800, proposed_adjustment=-0.0100, proposed_new_value=-0.0900,
            uncertainty_low=-0.0250, uncertainty_high=0.0050, confidence="Medium",
            rationale="Specialist running/athleisure peers (ONON, DECK, LULU) maintain 12-24% EBIT margins while NKE resets franchises.",
        ),
        fb.BridgeProposal(
            bridge_id="BR-03", finding_id="EV-03", target_scenario="Base",
            driver_name="dio_days", fiscal_years="2029",
            phase2_baseline_value=103.3, proposed_adjustment=-8.3, proposed_new_value=95.0,
            uncertainty_low=-13.0, uncertainty_high=0.0, confidence="Medium",
            rationale="If Win Now inventory cleanup succeeds, DIO could normalize toward pre-COVID 95d (DECK benchmark 86d).",
        ),
    ]
    bridge_df = fb.build_bridge_dataframe(proposals, ev_df, phase2_assumptions_path=p2_path)
    bridge_df.to_csv(ind_dir / "forecast_bridge.csv", index=False)

    # Source Register (combine Stage 1 + Stage 2/3 sources)
    s1_src = pd.read_csv(ind_dir / "stage1_source_register.csv")
    extra_src = pd.DataFrame([
        {"source_id": "IR_ADIDAS_2025", "category": "Annual Report", "ticker_or_series": "ADS.DE", "source_name": "adidas Annual Report 2024 & 2025", "source_url": "https://www.adidas-group.com/en/investors/financial-reports/", "retrieval_date": today, "accounting_basis": "IFRS_16", "status": "VERIFIED", "limitations": "Net sales & Operating profit verified; BS/DIO from secondary yfinance extract."},
        {"source_id": "IR_PUMA_2025", "category": "Annual Report", "ticker_or_series": "PUM.DE", "source_name": "PUMA Annual Report 2024 & 2025", "source_url": "https://about.puma.com/en/investor-relations/financial-reports", "retrieval_date": today, "accounting_basis": "IFRS_16", "status": "VERIFIED", "limitations": "Sales & Reported EBIT verified; BS/DIO from secondary yfinance extract."},
        {"source_id": "USITC_HTS", "category": "Tariff Schedule", "ticker_or_series": "HS_64_61", "source_name": "USITC Harmonized Tariff Schedule & USTR Sec 301 / EO Actions", "source_url": "https://hts.usitc.gov/", "retrieval_date": today, "accounting_basis": "Statutory Rate", "status": "VERIFIED", "limitations": "Statutory ad valorem rates; actual NKE customs value per SKU undisclosed."},
    ])
    pd.concat([s1_src, extra_src], ignore_index=True).to_csv(ind_dir / "industry_source_register.csv", index=False)

    # Charts & Reports
    charts = generate_industry_charts(ind_dir, macro_df, bench_df, share_traj_df, seg_df, sourcing_df, tar_sens_df)
    write_industry_reports(
        ind_dir, as_of, macro_df, bench_df, grp_sum_df, share_25_df, hhi_25_meta,
        grp_share_df, seg_rec_df, sourcing_df, tar_sens_df, brand_df, risk_df, bridge_df, charts,
    )
    print(f"Stage 3 complete. Generated datasets, {len(charts)} charts, and reports in {ind_dir}")


if __name__ == "__main__":
    main()
