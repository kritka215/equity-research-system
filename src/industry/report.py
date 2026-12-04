"""
Phase 4 — Stage 3: Industry & Competitive Intelligence Report Generator.

Produces industry_intelligence_report.md and industry_methodology.md in
data/processed/nke/industry/, strictly separating FACT, DERIVED_FACT,
THIRD_PARTY_ESTIMATE, ASSUMPTION, and ANALYST_JUDGMENT.
"""
from __future__ import annotations

from pathlib import Path
import pandas as pd


def _df_to_md(df: pd.DataFrame) -> str:
    if df.empty:
        return "_No rows available._"
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    lines = [header, sep]
    for _, row in df.iterrows():
        vals = []
        for v in row.values:
            if pd.isna(v):
                vals.append("N/A")
            elif isinstance(v, float):
                vals.append(f"{v:.4f}" if abs(v) < 10 else f"{v:,.1f}")
            else:
                vals.append(str(v))
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def write_industry_reports(
    out_dir: Path,
    as_of: str,
    macro_df: pd.DataFrame,
    bench_df: pd.DataFrame,
    grp_sum_df: pd.DataFrame,
    share_25_df: pd.DataFrame,
    hhi_meta: dict,
    grp_share_df: pd.DataFrame,
    seg_rec_df: pd.DataFrame,
    sourcing_df: pd.DataFrame,
    tar_sens_df: pd.DataFrame,
    brand_df: pd.DataFrame,
    risk_df: pd.DataFrame,
    bridge_df: pd.DataFrame,
    charts: list[str],
) -> None:
    fy25 = bench_df[bench_df["fiscal_year"] == 2025][[
        "ticker", "peer_group", "period_end", "accounting_basis", "revenue_usd_m",
        "revenue_growth", "gross_margin", "ebit_margin_reported",
        "ebitda_margin_reported", "ebitda_margin_lease_adjusted_proxy",
        "dio_days", "lease_adjustment_status",
    ]].sort_values("revenue_usd_m", ascending=False)

    latest_macro = macro_df.tail(5)

    report = f"""# NIKE (NKE) — PHASE 4 INDUSTRY & COMPETITIVE INTELLIGENCE REPORT

**As-Of Date:** {as_of}  
**Subject Company:** Nike, Inc. (`NKE`, US GAAP ASC 842, FYE May 31)  
**Scope:** Workstreams A–G built strictly on Stage 2 normalized data (`normalized_peer_financials.csv`, `normalized_nke_segments.csv`, `normalized_sourcing_concentration.csv`, `normalized_tariff_schedule.csv`).

---

## Epistemic Classification Standard
- **FACT:** Audited SEC 10-K / 20-F XBRL tags, verified Adidas/Puma Annual Report disclosures, FRED government releases, USITC tariff schedules.
- **DERIVED_FACT:** Ratios, FX translations (`DEXUSEU`, `DEXSZUS`), and segment sums computed deterministically from reported facts.
- **THIRD_PARTY_ESTIMATE:** External industry TAM figures (marked `UNAVAILABLE` where no free verifiable source exists).
- **ASSUMPTION:** Hypothetical tariff customs-to-COGS ratios and scenario shocks.
- **ANALYST_JUDGMENT:** Competitive positioning synthesis and non-destructive Forecast Bridge proposals.

---

## Workstream A — Global Industry Overview & US Retail Demand Proxy

Using verified FRED / US Census releases (`RSCCAS`, `RSAFS`, `PCE`, `CPIAUCSL`, `PCOTTINDUSDM`, `DCOILWTICO`), US Clothing & Accessories retail sales (`RSCCAS`) serve strictly as a **US retail demand proxy** (**FACT**). **2026 is a partial year** (`RSCCAS`/`RSAFS`/`CPIAUCSL` through `2026-10-01`; `PCE`/`PCOTTINDUSDM` through `2026-09-01`; `DCOILWTICO` through `2026-11-17`). Do **not** extrapolate US retail indicators into global sportswear TAM or global industry growth.

{_df_to_md(latest_macro)}

**Data Limitation (FACT):** Free global sportswear TAM databases (Euromonitor, Circana/NPD, Statista) are unavailable and remain marked `UNAVAILABLE`; no global market-size figure is fabricated.

---

## Workstream B — Competitive Landscape & Peer Benchmarking

Peers are organized into configurable competitive groups (`NKE` excluded from peer medians). `ADS.DE` and `PUM.DE` FY2024–FY2025 revenues and EBIT are verified against official Annual Reports; other `yfinance` balance-sheet items are explicitly labeled secondary/unverified. `ONON` (`IFRS 16`, CHF) includes a separate **lease-adjusted EBITDA proxy** (`EBITDA - lease_payments`); `ADS.DE` and `PUM.DE` remain `Not_Comparable` on lease-adjusted EBITDA because lease cash outflows are unavailable in the cached extract.

### FY2025 Latest Reported Fiscal-Year Comparison (Asynchronous Year-Ends: Feb–Dec 2025, USD Millions)
*Note: Fiscal year-ends differ materially across peers (`LULU` `2025-02-02`, `DECK`/`UAA`/`VFC` `2025-03`, `NKE` `2025-05-31`, `ADS.DE`/`PUM.DE`/`ONON`/`COLM` `2025-12-31`). These are latest-reported fiscal-year comparisons, not synchronized calendar-year comparisons.*
{_df_to_md(fy25)}

### Peer Group Medians (FY2025, Subject `NKE` Excluded)
{_df_to_md(grp_sum_df)}

**ANALYST_JUDGMENT:** Specialist challengers (`LULU` `23.7%` EBIT margin, `DECK` `23.6%`, `ONON` `12.5%` EBIT / `62.8%` GM) dramatically outperform legacy global scale peers (`NKE` `8.0%`, `ADS.DE` `8.3%`, `PUM.DE` `-4.9%`, `UAA` `-3.6%`), confirming that category focus and full-price scarcity — rather than raw scale — currently govern industry profitability.

---

## Workstream C — Tracked-Universe Share & Competitive Positioning

**CRITICAL DENOMINATOR CAVEAT:** Because no free comprehensive global TAM exists (`third_party_tam_share = UNAVAILABLE`), the table below reports **Selected 9-Company Public Sample Share ONLY** (`tracked_universe_hhi = {hhi_meta['hhi_value']:,.1f}` on `${hhi_meta['tracked_universe_total_usd_m']:,.1f}M` combined FY2025 revenue). It excludes private/regional competitors (New Balance, Anta, Li-Ning, Skechers, Asics) and **is NOT industry market share**.

{_df_to_md(share_25_df[['ticker', 'peer_group', 'revenue_usd_m', 'tracked_universe_share', 'tam_share_status']])}

### Homogeneous Peer-Group Sample Shares (FY2025)
{_df_to_md(grp_share_df[['peer_group', 'ticker', 'revenue_usd_m', 'group_sample_share', 'group_sample_hhi']])}

---

## Workstream D — Product, Geographic & Channel Segment Analysis

Product, Geography, and Channel are reconciled **independently** against consolidated GAAP revenue (`normalized_nke_segments.csv`). Unverified FY2025–FY2026 sub-segments are marked `unavailable` rather than estimated, and FY2024 differences are preserved neutrally as `unreconciled_difference`.

{_df_to_md(seg_rec_df)}

---

## Workstream E — Supply Chain & Tariff Sensitivity

Disclosed FY2024 10-K Item 1 manufacturing unit shares (`Vietnam 50%` Footwear / `28%` Apparel; `Indonesia 27%` Footwear; `China 18%` Footwear / `16%` Apparel) measure **unit concentration only** — not US import share or customs value. Hypothetical gross-margin sensitivities below are explicitly labelled **`MODELLED_SENSITIVITY_NOT_REPORTED_COST`** (assuming `42%` US revenue share and `0.65` FOB-to-COGS ratio):

### Disclosed Manufacturing Unit Concentration (FACT)
{_df_to_md(sourcing_df[['fiscal_year', 'product_category', 'origin_country', 'share_of_units_pct', 'disclosure_status']])}

### Modelled Tariff Margin Sensitivity Scenarios (ASSUMPTION / ESTIMATE)
{_df_to_md(tar_sens_df[['scenario_label', 'origin_country', 'product_category', 'incremental_rate_shock', 'estimated_tariff_cost_usd_m', 'gross_margin_impact_bps', 'status']])}

---

## Workstream F — Brand Strength, Pricing Power & Distribution Proxies

The table below reports **financial proxies** (`gross_margin` level & 5Y stability, `dio_days`, `sga_pct_rev`) across FY2021–FY2025. **Methodology Caveat:** Gross margin and DIO differences are **not standalone proof of pricing power or brand equity**—they are heavily influenced by DTC vs wholesale channel mix (`LULU` DTC-dominant vs `NKE` wholesale-heavy) and product category mix (`ONON` ultra-premium running). Direct brand-equity evidence (NPS scores, brand-equity surveys, resale premiums, full-price sell-through %) is **unavailable** from free SEC filings and is not fabricated.

{_df_to_md(brand_df)}

**ANALYST_JUDGMENT:** Nike's FY2025 gross margin (`42.7%`) trails `ONON` (`62.8%`), `LULU` (`59.2%`), `DECK` (`57.9%`), and `ADS.DE` (`51.6%`), while NKE's `DIO` (`103.1` days) sits higher than `DECK` (`86.1` days), consistent with promotional clearance and channel-mix differences rather than direct brand-survey proof.

---

## Workstream G — Structural Risks & Non-Destructive Forecast Bridge

### Industry Risk Register
{_df_to_md(risk_df)}

### Research-to-Model Forecast Bridge (`PENDING_ANALYST_REVIEW` — Phase 2 Unmodified)
*Classification:* `BR-01` is a **hypothetical tariff sensitivity scenario** (zero pass-through, unmitigated); `BR-02` and `BR-03` are **operational monitoring proposals** requiring analyst judgment before any Phase 2 override.
{_df_to_md(bridge_df[['bridge_id', 'finding_id', 'target_scenario', 'driver_name', 'fiscal_years', 'phase2_baseline_value', 'proposed_adjustment', 'proposed_new_value', 'confidence', 'approval_status']])}

---

## Generated Charts
{', '.join(charts)}
"""
    (out_dir / "industry_intelligence_report.md").write_text(report, encoding="utf-8")

    meth = f"""# PHASE 4 — INDUSTRY INTELLIGENCE METHODOLOGY

**As-Of Date:** {as_of}  
**Architecture:** Reusable engines in `erp_core/peer_benchmarking.py`, `erp_core/industry_metrics.py`, `erp_core/forecast_bridge.py`; Stage 2 normalized layer in `src/industry/normalize_industry_data.py`; Stage 3 orchestration in `src/industry/build_industry_intelligence.py`.

1. **Currency & FX:** Flow metrics translated at fiscal-period arithmetic mean (`DEXUSEU` multiply for EUR; `1/DEXSZUS` multiply for CHF); balance-sheet stocks translated at fiscal period-end FX.
2. **Accounting Basis:** US GAAP ASC 842 vs IFRS 16 preserved separately. `ONON` lease-adjusted EBITDA (`EBITDA - lease_payments`) is explicitly a proxy, not a definitive US GAAP equivalent. `ADS.DE`/`PUM.DE` lease outflows are unavailable and left `NaN`.
3. **Missing Data:** Missing XBRL tags and unverified 10-K sub-segments remain `unavailable` (`NaN`), never zero-filled.
4. **Segment Separation:** Product, Geography, and Channel are never summed across dimensions; differences vs consolidated revenue are reported neutrally as `unreconciled_difference`.
5. **Non-Destructive Bridge:** `forecast_bridge.csv` validates against Phase 2 `forecast_assumptions.csv` read-only and defaults to `PENDING_ANALYST_REVIEW`.
"""
    (out_dir / "industry_methodology.md").write_text(meth, encoding="utf-8")
