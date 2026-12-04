"""
Company-Level and Universe-Level Forensic Report Generators (Markdown + CSV).
"""
from __future__ import annotations

from pathlib import Path
import pandas as pd


def render_company_report(
    ticker: str,
    raw_hist: pd.DataFrame,
    beneish: pd.DataFrame,
    sloan: pd.DataFrame,
    piotroski: pd.DataFrame,
    altman: pd.DataFrame,
    reality: pd.DataFrame,
) -> str:
    g = raw_hist[raw_hist["ticker"] == ticker].sort_values("fiscal_year")
    cname = g["company_name"].iloc[0]
    sector = g["sector"].iloc[0]
    fys = list(g["fiscal_year"].astype(int))
    latest_fy = fys[-1]

    lines = [
        f"# FORENSIC ACCOUNTING REPORT — {cname} ({ticker})",
        "",
        f"**Sector:** {sector} | **CIK:** `{g['cik'].iloc[0]}` | **Coverage:** `FY{fys[0]}–FY{latest_fy}` ({len(fys)} years) | **FYE:** `{g['period_end'].iloc[-1]}`",
        "",
        "## A. Financial History (USD Millions, Point-in-Time Earliest 10-K Vintage)",
        "",
        "| FY | Revenue | EBIT | Net Income (Cont.) | CFO | Total Assets | Equity |",
        "|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for _, r in g.iterrows():
        lines.append(
            f"| {int(r['fiscal_year'])} | ${r['revenue']:,.1f} | ${r['operating_income']:,.1f} | "
            f"${r['net_income_continuing']:,.1f} | ${r['cfo']:,.1f} | ${r['total_assets']:,.1f} | ${r['equity']:,.1f} |"
        )

    lines.extend(["", "## B. Beneish M-Score (Screening Threshold > -1.78)", ""])
    b_sub = beneish[beneish["ticker"] == ticker] if not beneish.empty else pd.DataFrame()
    if not b_sub.empty:
        lines.append("| FY | DSRI | GMI | AQI | SGI | DEPI | SGAI | TATA | LVGI | M-Score | Status |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for _, r in b_sub.iterrows():
            lines.append(
                f"| {int(r['fiscal_year'])} | {r['dsri']} | {r['gmi']} | {r['aqi']} | {r['sgi']} | "
                f"{r['depi']} | {r['sgai']} | {r['tata']} | {r['lvgi']} | {r['m_score']} | `{r['screening_flag']}` |"
            )

    lines.extend(["", "## C. Sloan Accrual Analysis", ""])
    s_sub = sloan[sloan["ticker"] == ticker] if not sloan.empty else pd.DataFrame()
    if not s_sub.empty:
        lines.append("| FY | Accrual Ratio | Cash Conversion (CFO/NI) | Cumulative CC | High-Accrual Streak | Status |")
        lines.append("|---:|---:|---:|---:|---:|---|")
        for _, r in s_sub.iterrows():
            lines.append(
                f"| {int(r['fiscal_year'])} | {r['accrual_ratio']} | {r['cash_conversion']} | "
                f"{r['cumulative_cash_conversion']} | {int(r['high_accrual_streak_years'])} | `{r['cash_conversion_status']}` |"
            )

    lines.extend(["", "## D. Piotroski F-Score (9 Signals)", ""])
    p_sub = piotroski[piotroski["ticker"] == ticker] if not piotroski.empty else pd.DataFrame()
    if not p_sub.empty:
        lines.append("| FY | F1 | F2 | F3 | F4 | F5 | F6 | F7 | F8 | F9 | Total | Partial (Avail) |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|")
        for _, r in p_sub.iterrows():
            lines.append(
                f"| {int(r['fiscal_year'])} | {r['f1_roa_pos']} | {r['f2_cfo_pos']} | {r['f3_roa_delta']} | "
                f"{r['f4_cfo_gt_ni']} | {r['f5_lev_lower']} | {r['f6_cr_higher']} | {r['f7_no_dilution']} | "
                f"{r['f8_gm_higher']} | {r['f9_at_higher']} | {r['f_score_total']} | {int(r['f_score_partial'])} ({int(r['signals_available'])}/9) |"
            )

    lines.extend(["", "## E. Altman Z-Score", ""])
    a_sub = altman[altman["ticker"] == ticker] if not altman.empty else pd.DataFrame()
    if not a_sub.empty:
        lines.append(f"**Formulation:** `{a_sub['formulation'].iloc[-1]}`")
        lines.append("")
        lines.append("| FY | X1 | X2 | X3 | X4 | X5 | Z-Score | Zone |")
        lines.append("|---:|---:|---:|---:|---:|---:|---:|---|")
        for _, r in a_sub.iterrows():
            lines.append(
                f"| {int(r['fiscal_year'])} | {r['x1']} | {r['x2']} | {r['x3']} | {r['x4']} | {r['x5']} | {r['z_score']} | `{r['distress_zone']}` |"
            )

    lines.extend(["", "## F. Financial Reality Checks & Interpretation", ""])
    rc_sub = reality[reality["ticker"] == ticker] if not reality.empty else pd.DataFrame()
    if rc_sub.empty:
        lines.append("No reality-check threshold flags triggered across the analyzed history.")
    else:
        lines.append("| FY | Rule | Severity | Metric | Threshold | Explanation |")
        lines.append("|---:|---|---|---:|---:|---|")
        for _, r in rc_sub.iterrows():
            lines.append(f"| {int(r['fiscal_year'])} | {r['rule_id']} ({r['rule_name']}) | {r['severity']} | {r['metric_value']} | {r['threshold']} | {r['explanation']} |")

    lines.extend([
        "",
        "## G. Screening Caveat",
        "Forensic indicators and reality-check flags are statistical/rule-based screening prompts for analyst investigation, not proof of accounting manipulation or bankruptcy.",
    ])
    return "\n".join(lines)


def render_universe_report(res: dict[str, pd.DataFrame]) -> str:
    panel = res["panel"]
    ben = res["beneish"]
    sln = res["sloan"]
    pio = res["piotroski"]
    alt = res["altman"]
    rc = res["reality_checks"]

    n_cos = panel["ticker"].nunique()
    n_obs = len(panel)
    latest = panel.sort_values("fiscal_year").groupby("ticker").tail(1)

    lines = [
        "# PHASE 7 — US NON-FINANCIAL UNIVERSE FORENSIC REPORT",
        "",
        f"**Companies Covered:** {n_cos} | **Total Company-Year Observations:** {n_obs} | **Banks Excluded:** `JPM` (handled in `erp_core/banking/`)",
        "",
        "## 1. Sector Distribution",
        "",
        "| Sector | Companies | Company-Years |",
        "|---|---:|---:|",
    ]
    for sec, grp in panel.groupby("sector"):
        lines.append(f"| {sec} | {grp['ticker'].nunique()} | {len(grp)} |")

    lines.extend(["", "## 2. Latest-Year Screening Summary (No Composite Ranking)", ""])
    if not ben.empty:
        elev_ben = ben[ben["screening_flag"] == "elevated_manipulation_risk_indicator"]
        lines.append(f"- **Beneish M-Score (> -1.78):** {len(elev_ben)} elevated company-year observations out of {ben['m_score'].notna().sum()} valid scores.")
    if not sln.empty:
        hi_acc = sln[sln["accrual_ratio"] > 0.05]
        lines.append(f"- **Sloan Accruals (> +5% of Avg Assets):** {len(hi_acc)} company-years out of {sln['accrual_ratio'].notna().sum()} valid observations.")
    if not pio.empty:
        valid_p = pio["f_score_total"].dropna()
        lines.append(f"- **Piotroski F-Score (complete 9/9):** Mean = {valid_p.mean():.2f}, Median = {valid_p.median():.1f} across {len(valid_p)} complete company-years.")
    if not alt.empty:
        dist_a = alt[alt["distress_zone"] == "distress_screening_flag"]
        lines.append(f"- **Altman Distress Screening Flags:** {len(dist_a)} company-years out of {alt['z_score'].notna().sum()} valid Z/Z'' scores.")
    if not rc.empty:
        lines.append(f"- **Reality-Check Flags Triggered:** {len(rc)} total flags across {rc['ticker'].nunique()} companies.")

    lines.extend(["", "## 3. Latest Fiscal Year Snapshot by Company", ""])
    lines.append("| Ticker | Sector | Latest FY | M-Score | Accrual Ratio | F-Score (Partial) | Altman Z/Z'' | RC Flags |")
    lines.append("|---|---|---:|---:|---:|---:|---:|---:|")
    for _, r in latest.sort_values("ticker").iterrows():
        lines.append(
            f"| {r['ticker']} | {r['sector']} | {int(r['fiscal_year'])} | {r.get('m_score', 'nan')} | "
            f"{r.get('accrual_ratio', 'nan')} | {r.get('f_score_total', 'nan')} ({r.get('f_score_partial', '0')}) | "
            f"{r.get('z_score', 'nan')} | {int(r.get('reality_check_flag_count', 0))} |"
        )
    return "\n".join(lines)
