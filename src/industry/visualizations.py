"""
Phase 4 — Stage 3: Industry & Competitive Intelligence Visualizations.

Generates 6 headless matplotlib/seaborn PNG charts in data/processed/nke/industry/.
"""
from __future__ import annotations

from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns


def generate_industry_charts(
    out_dir: Path,
    macro_df: pd.DataFrame,
    bench_df: pd.DataFrame,
    share_traj_df: pd.DataFrame,
    seg_df: pd.DataFrame,
    sourcing_df: pd.DataFrame,
    tar_sens_df: pd.DataFrame,
) -> list[str]:
    sns.set_theme(style="whitegrid", font_scale=0.95)
    charts: list[str] = []

    # 1. Industry Macro Demand (RSCCAS vs RSAFS YoY %)
    fig, ax = plt.subplots(figsize=(10, 4.8))
    if not macro_df.empty:
        ax.plot(macro_df["year"], macro_df["rsccas_yoy_pct"] * 100, marker="o", linewidth=2.0, label="US Clothing & Accessories Retail (RSCCAS)")
        ax.plot(macro_df["year"], macro_df["rsafs_yoy_pct"] * 100, marker="s", linestyle="--", linewidth=1.6, label="US Total Retail & Food Services (RSAFS)")
        ax.axhline(0, color="black", linewidth=0.8, alpha=0.6)
    ax.set_title("US Apparel & Footwear Retail Demand vs Total Retail (FRED Annual YoY %)")
    ax.set_ylabel("YoY Growth (%)")
    ax.legend()
    fig.tight_layout()
    p1 = out_dir / "01_industry_macro_demand.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    charts.append(p1.name)

    # 2. Peer Revenue Growth vs Reported EBIT Margin (FY2025)
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    fy25 = bench_df[bench_df["fiscal_year"] == 2025].dropna(subset=["revenue_growth", "ebit_margin_reported"])
    palette = {
        "subject": "#d62728",
        "direct_global": "#1f77b4",
        "specialist_premium": "#2ca02c",
        "athletic_sportswear": "#ff7f0e",
        "adjacent_outdoor": "#9467bd",
    }
    for _, r in fy25.iterrows():
        c = palette.get(r["peer_group"], "#7f7f7f")
        marker = "^" if str(r["accounting_basis"]).startswith("IFRS") else "o"
        ax.scatter(r["revenue_growth"] * 100, r["ebit_margin_reported"] * 100, s=130, color=c, marker=marker)
        ax.annotate(f"{r['ticker']} ({'IFRS' if marker=='^' else 'GAAP'})",
                    (r["revenue_growth"] * 100 + 0.6, r["ebit_margin_reported"] * 100 + 0.4), fontsize=8.5)
    ax.axhline(0, color="gray", linestyle="--", linewidth=0.8)
    ax.axvline(0, color="gray", linestyle="--", linewidth=0.8)
    ax.set_title("FY2025 Competitive Positioning: Revenue Growth (USD) vs Reported EBIT Margin")
    ax.set_xlabel("FY2025 USD Revenue Growth (%)")
    ax.set_ylabel("FY2025 Reported EBIT Margin (%)")
    fig.tight_layout()
    p2 = out_dir / "02_peer_growth_vs_ebit.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    charts.append(p2.name)

    # 3. Brand & Pricing Power Proxies: Gross Margin vs DIO Days (FY2025)
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    fy25_gm = bench_df[bench_df["fiscal_year"] == 2025].dropna(subset=["gross_margin", "dio_days"])
    for _, r in fy25_gm.iterrows():
        c = palette.get(r["peer_group"], "#7f7f7f")
        ax.scatter(r["dio_days"], r["gross_margin"] * 100, s=130, color=c)
        ax.annotate(r["ticker"], (r["dio_days"] + 2.0, r["gross_margin"] * 100 + 0.4), fontsize=9, fontweight="bold")
    ax.set_title("Pricing Power & Inventory Discipline: Gross Margin vs DIO Days (FY2025)")
    ax.set_xlabel("Days Inventory Outstanding (DIO, Days)")
    ax.set_ylabel("Gross Margin (%)")
    fig.tight_layout()
    p3 = out_dir / "03_brand_pricing_gm_dio.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    charts.append(p3.name)

    # 4. Nike Reported Geography & Channel Comparison (FY2024 vs FY2025/2026 where reported)
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    geo = seg_df[(seg_df["dimension"] == "Geography") & (seg_df["fiscal_year"].isin([2024, 2025]))].dropna(subset=["revenue_usd_m"])
    if not geo.empty:
        piv_g = geo.pivot(index="segment_name", columns="fiscal_year", values="revenue_usd_m")
        piv_g.plot(kind="bar", ax=axes[0], color=["#1f77b4", "#aec7e8"])
        axes[0].set_title("NKE Geographic Revenue (Reported 10-K; APLA FY25 Unavail.)")
        axes[0].set_ylabel("USD Millions")
        axes[0].tick_params(axis="x", rotation=25)
    ch = seg_df[(seg_df["dimension"] == "Channel") & (seg_df["fiscal_year"].isin([2024, 2026]))].dropna(subset=["revenue_usd_m"])
    if not ch.empty:
        piv_c = ch.pivot(index="segment_name", columns="fiscal_year", values="revenue_usd_m")
        piv_c.plot(kind="bar", ax=axes[1], color=["#2ca02c", "#98df8a"])
        axes[1].set_title("NKE Channel Revenue (FY2024 vs FY2026 10-K)")
        axes[1].set_ylabel("USD Millions")
        axes[1].tick_params(axis="x", rotation=0)
    fig.tight_layout()
    p4 = out_dir / "04_nke_segment_dimensions.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    charts.append(p4.name)

    # 5. Supply Chain Sourcing Concentration & Modelled Tariff Sensitivity
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.8))
    piv_s = sourcing_df.pivot(index="origin_country", columns="product_category", values="share_of_units_pct").fillna(0) * 100
    piv_s.plot(kind="bar", ax=axes[0], color=["#1f77b4", "#ff7f0e"])
    axes[0].set_title("NKE Disclosed Manufacturing Unit Share (FY24 10-K Item 1)")
    axes[0].set_ylabel("Share of Units (%)")
    axes[0].tick_params(axis="x", rotation=20)

    if not tar_sens_df.empty:
        axes[1].bar(tar_sens_df["scenario_label"], tar_sens_df["gross_margin_impact_bps"].abs(), color="#d62728", alpha=0.8)
        axes[1].set_title("Hypothetical Tariff Sensitivity (Modelled bps, NOT Reported Cost)")
        axes[1].set_ylabel("Gross Margin Drag (bps)")
        axes[1].tick_params(axis="x", rotation=20)
    fig.tight_layout()
    p5 = out_dir / "05_supply_chain_sourcing_tariffs.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    charts.append(p5.name)

    # 6. Selected 9-Company Public Sample Revenue Share Trajectory (2022-2025)
    fig, ax = plt.subplots(figsize=(10, 5))
    if not share_traj_df.empty:
        piv_sh = share_traj_df.pivot(index="fiscal_year", columns="ticker", values="tracked_universe_share") * 100
        for col in ["NKE", "ADS.DE", "LULU", "VFC", "PUM.DE", "DECK", "UAA", "ONON", "COLM"]:
            if col in piv_sh.columns:
                lw = 2.4 if col == "NKE" else 1.4
                ax.plot(piv_sh.index, piv_sh[col], marker="o", linewidth=lw, label=col)
    ax.set_title("Selected 9-Company Public Sample Revenue Share (NOT Industry Market Share)")
    ax.set_ylabel("Share of 9-Company Sample (%)")
    ax.set_xlabel("Fiscal Year")
    ax.legend(ncol=3, fontsize=8)
    fig.tight_layout()
    p6 = out_dir / "06_tracked_sample_share_trajectory.png"
    fig.savefig(p6, dpi=150)
    plt.close(fig)
    charts.append(p6.name)

    return charts
