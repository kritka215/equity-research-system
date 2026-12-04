"""
Unified Multi-Company Pipeline Runner for Hindustan Unilever (HINDUNILVR.NS, Ind AS, INR).

Reuses frozen erp_core engines + erp_core.business_models.consumer_staples without
modifying any Phase 1-5 core modules or Nike/Adidas outputs.
All HUL outputs are isolated in data/processed/hindunilvr/.
"""
from __future__ import annotations

import sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
import yfinance as yf

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import (
    performance as perf,
    forecast as fc,
    dcf,
    market_data as md,
    market_intel as mi,
    macro as mc,
    peer_benchmarking as pb,
)
from erp_core.business_models.common import build_peer_long_rows_from_yf
from erp_core.business_models.consumer_staples import (
    analyze_fmcg_economics,
    compute_vpm_revenue_bridge,
    model_input_cost_sensitivity,
    build_fmcg_forecast_drivers,
)
from src.fundamentals.hul_normalization import build_hul_normalized

FMCG_PEER_META = {
    "NESTLEIND.NS": ("Nestle India Ltd.", "indian_fmcg", "IND_AS_116", "IND_AS_116", "INR", 3),
    "BRITANNIA.NS": ("Britannia Industries Ltd.", "indian_fmcg", "IND_AS_116", "IND_AS_116", "INR", 3),
    "ITC.NS": ("ITC Limited", "indian_fmcg", "IND_AS_116", "IND_AS_116", "INR", 3),
    "GODREJCP.NS": ("Godrej Consumer Products Ltd.", "indian_fmcg", "IND_AS_116", "IND_AS_116", "INR", 3),
    "PG": ("Procter & Gamble Co.", "global_fmcg", "US_GAAP_ASC842", "ASC_842", "USD", 6),
    "CL": ("Colgate-Palmolive Co.", "global_fmcg", "US_GAAP_ASC842", "ASC_842", "USD", 12),
    "NESN.SW": ("Nestle S.A.", "global_fmcg", "IFRS_16", "IFRS_16", "CHF", 12),
}


def _fy_fx_pair(series: pd.Series, fy: int, fy_end_month: int, invert: bool = True) -> tuple[float, float]:
    """Return (annual_avg_to_usd, period_end_to_usd) for a given fiscal year."""
    if fy_end_month == 3:
        ps, pe = f"{fy - 1}-04-01", f"{fy}-03-31"
    else:
        ps, pe = f"{fy}-01-01", f"{fy}-12-31"
    s_avg = float(series.loc[ps:pe].dropna().mean())
    s_end = float(series.loc[:pe].dropna().iloc[-1])
    return (1.0 / s_avg, 1.0 / s_end) if invert else (s_avg, s_end)


def _build_fmcg_peers(hul_hist: pd.DataFrame, ind_dir: Path) -> pd.DataFrame:
    dexinus, _ = fetch_series("DEXINUS")
    dexszus, _ = fetch_series("DEXSZUS")

    rows: list[dict] = []
    for fy in (2025, 2026):
        h = hul_hist.loc[fy]
        inr_avg, inr_end = _fy_fx_pair(dexinus, fy, 3, invert=True)
        for metric_name in ("revenue", "cost_of_revenue", "gross_profit", "sga", "operating_income",
                            "net_income", "da", "inventory", "receivables", "accounts_payable"):
            val_inr = float(h[metric_name]) if pd.notna(h[metric_name]) else np.nan
            is_flow = metric_name in ("revenue", "cost_of_revenue", "gross_profit", "sga", "operating_income", "net_income", "da")
            fx_rate = inr_avg if is_flow else inr_end
            rows.append({
                "ticker": "HINDUNILVR.NS", "company_name": "Hindustan Unilever Limited",
                "peer_group": "subject", "fiscal_year": fy, "period_end": f"{fy}-03-31",
                "accounting_basis": "IND_AS_116", "lease_treatment": "IND_AS_116_incl_debt",
                "comparability_flag": "ind_as_inr_fye_mar", "local_currency": "INR",
                "metric_name": metric_name,
                "value_local_m": round(val_inr, 2) if pd.notna(val_inr) else np.nan,
                "value_usd_m": round(val_inr * fx_rate, 2) if pd.notna(val_inr) else np.nan,
                "fx_rate_to_usd": round(fx_rate, 6),
                "fx_basis": "fy_annual_avg" if is_flow else "period_end",
                "value_status": "reported" if pd.notna(val_inr) else "unavailable",
                "source_url": "https://finance.yahoo.com/quote/HINDUNILVR.NS/financials",
            })

    cache_dir = ROOT / "data/external/industry"
    cache_dir.mkdir(parents=True, exist_ok=True)
    for tk, (cname, pgroup, acct, lease, curr, fym) in FMCG_PEER_META.items():
        safe = tk.replace(".", "_")
        is_p = cache_dir / f"{safe}_income_stmt_raw.csv"
        bs_p = cache_dir / f"{safe}_balance_sheet_raw.csv"
        cf_p = cache_dir / f"{safe}_cashflow_raw.csv"
        if not (is_p.exists() and bs_p.exists() and cf_p.exists()):
            tkr = yf.Ticker(tk)
            tkr.income_stmt.to_csv(is_p)
            tkr.balance_sheet.to_csv(bs_p)
            tkr.cashflow.to_csv(cf_p)
        inc = pd.read_csv(is_p, index_col=0)
        bs = pd.read_csv(bs_p, index_col=0)
        cf = pd.read_csv(cf_p, index_col=0)
        fx_by_fy = None
        if curr == "INR":
            fx_by_fy = {int(str(c)[:4]): _fy_fx_pair(dexinus, int(str(c)[:4]), fym, invert=True) for c in inc.columns[:2]}
        elif curr == "CHF":
            fx_by_fy = {int(str(c)[:4]): _fy_fx_pair(dexszus, int(str(c)[:4]), fym, invert=True) for c in inc.columns[:2]}
        rows.extend(build_peer_long_rows_from_yf(
            ticker=tk, company_name=cname, peer_group=pgroup,
            accounting_basis=acct, lease_treatment=lease,
            comparability_flag=f"{acct.lower()}_{curr.lower()}_fye_m{fym}",
            local_currency=curr, inc=inc, bs=bs, cf=cf, fx_to_usd=1.0, fx_by_fy=fx_by_fy, max_years=2,
        ))

    norm_peers = pd.DataFrame(rows)
    norm_peers.to_csv(ind_dir / "fmcg_peer_normalized.csv", index=False)
    sel = pb.select_peers(norm_peers, subject_ticker="HINDUNILVR.NS")
    bench = pb.compute_peer_metrics(sel)
    bench.to_csv(ind_dir / "fmcg_peer_benchmarking.csv", index=False)
    return bench


def fetch_series(sid: str):
    return mc.fetch_fred_series(sid, cache_dir=ROOT / "data/raw/macro", max_age_days=30)


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config/HINDUNILVR.yaml").read_text(encoding="utf-8"))
    ticker = cfg["ticker"]
    as_of = cfg["as_of"]
    val_date = cfg["valuation_date"]
    mkt_cfg = cfg["market"]
    fcfg = cfg["forecast"]

    hul_dir = ROOT / "data/processed/hindunilvr"
    fc_dir = hul_dir / "forecasting"
    val_dir = hul_dir / "valuation"
    mi_dir = hul_dir / "market_intelligence"
    ind_dir = hul_dir / "industry"
    for d in (hul_dir, fc_dir, val_dir, mi_dir, ind_dir):
        d.mkdir(parents=True, exist_ok=True)

    # ── 1. Ind AS Normalization & FMCG Disclosures ───────────────────────
    _, hist, fmcg_disc = build_hul_normalized()
    latest = hist.iloc[-1]

    # ── 2. Universal Performance + FMCG Business-Model Analytics ─────────
    perf_res = perf.run_performance(hist, include_leases_in_debt=bool(cfg["include_leases_in_debt"]))
    for name in ("derived", "ratios", "dupont", "growth", "working_capital", "cash_flow_quality", "summary"):
        obj = perf_res[name]
        if isinstance(obj, pd.DataFrame):
            obj.to_csv(hul_dir / f"performance_{name}.csv", index=True)

    fmcg_econ = analyze_fmcg_economics(hist, fmcg_disc)
    fmcg_econ.to_csv(hul_dir / "fmcg_economics.csv", index=True)

    # Disclosed historical VPM check (never fabricates undisclosed splits)
    vpm_hist = compute_vpm_revenue_bridge(volume_growth=None, price_growth=None, mix_growth=None)
    pd.DataFrame([
        {
            "disclosure_item": "Historical Volume / Price / Mix (VPM) Split",
            "status": vpm_hist["status"],
            "limitation": "Standardized Ind AS statements do not disclose exact product-level volume vs price vs mix splits.",
            "mitigation": "Historical VPM is marked unavailable; forward FY2027E-FY2031E scenarios use explicit analyst VPM assumptions in config/HINDUNILVR.yaml.",
        },
        {
            "disclosure_item": "Employee Benefits Expense Breakdown",
            "status": "unavailable_in_standardized_extract",
            "limitation": "Bundled inside Total Expenses / Other Operating Expenses in yfinance Ind AS extract; requires HUL Annual Report P&L Note extraction.",
            "mitigation": "Selling & Marketing (A&P) is reported separately (INR 84,630M in FY2026); residual opex is grouped under other_sga_pct.",
        },
    ]).to_csv(ind_dir / "hul_disclosure_limitations.csv", index=False)

    # Input-cost sensitivity on FY2026 base
    inp_sens = model_input_cost_sensitivity(
        base_revenue=float(latest["revenue"]),
        base_cogs=float(latest["cost_of_revenue"]),
        base_ebit=float(latest["operating_income"]),
    )
    inp_sens.to_csv(ind_dir / "hul_input_cost_sensitivity.csv", index=False)

    # ── 3. FMCG VPM-Driven 3-Statement Forecast (FY2027E-FY2031E) ────────
    sc_cfg = fcfg["scenarios"]
    fc_runs = {}
    for sc_name, sc_params in sc_cfg.items():
        asm = build_fmcg_forecast_drivers(horizon=int(fcfg["horizon"]), **sc_params)
        res = fc.run_forecast(hist, asm)
        assert res.max_balance_error < 1e-4, f"HUL {sc_name} BS error: {res.max_balance_error}"
        fc_runs[sc_name] = res

    pd.concat([r.income.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "forecast_income_statement.csv", index=False)
    pd.concat([r.balance.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "forecast_balance_sheet.csv", index=False)
    pd.concat([r.cashflow.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "forecast_cash_flow.csv", index=False)
    pd.concat([r.fcff.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "fcff_schedule.csv", index=False)

    # ── 4. Market Data, INR WACC & DCF Valuation ─────────────────────────
    price_cache = ROOT / "data/raw/prices"
    hul_px_raw = md.get_prices(ticker, start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    nifty_px_raw = md.get_prices(cfg["benchmark"], start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    sp_px_raw = md.get_prices("^GSPC", start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    hul_px, _ = mi.validate_price_df(hul_px_raw, ticker, as_of=as_of)
    nifty_px, _ = mi.validate_price_df(nifty_px_raw, cfg["benchmark"], as_of=as_of)
    sp_px, _ = mi.validate_price_df(sp_px_raw, "^GSPC", as_of=as_of)

    ref_price = float(hul_px.loc[pd.Timestamp(as_of), "Close"])
    shares_m = float(mkt_cfg["shares_override_m"])
    mkt_cap = ref_price * shares_m

    hul_w = md.to_returns(hul_px[hul_px.index >= mkt_cfg["beta_start"]], freq="W")
    nifty_w = md.to_returns(nifty_px[nifty_px.index >= mkt_cfg["beta_start"]], freq="W")
    beta_stats = md.estimate_beta(hul_w, nifty_w, years=5)

    debt_inr = float(latest["current_debt"] + latest["long_term_debt"] + latest["lease_liabilities"])
    cash_sti_inr = float(latest["cash"] + latest["short_term_investments"])
    net_debt_inr = debt_inr - cash_sti_inr
    rf_inr = float(mkt_cfg["risk_free_fallback"])

    wacc_res = dcf.wacc(dcf.WACCInputs(
        risk_free=rf_inr,
        beta=float(beta_stats["beta_blume"]),
        equity_risk_premium=float(mkt_cfg["equity_risk_premium"]),
        pre_tax_cost_of_debt=float(mkt_cfg["pre_tax_cost_of_debt"]),
        tax_rate=float(sc_cfg["Base"]["tax_rate"]),
        market_cap=mkt_cap,
        debt=debt_inr,
    ))

    term_g = float(fcfg["terminal_growth"])
    common_dcf = dict(
        valuation_date=val_date,
        fy_end_month=int(cfg["fy_end_month"]),
        label_offset=int(cfg["fy_label_offset"]),
        net_debt=net_debt_inr,
        shares_m=shares_m,
        mid_year=True,
    )
    dcf_gordon = dcf.dcf_from_forecast(fc_runs["Base"], wacc_res["wacc"], term_g, terminal_method="gordon", **common_dcf)
    dcf_vd = dcf.dcf_from_forecast(fc_runs["Base"], wacc_res["wacc"], term_g, terminal_method="value_driver", ronic=float(fcfg["ronic"]), **common_dcf)
    dcf_bear = dcf.dcf_from_forecast(fc_runs["Bear"], wacc_res["wacc"] + 0.005, term_g - 0.005, terminal_method="gordon", **common_dcf)
    dcf_bull = dcf.dcf_from_forecast(fc_runs["Bull"], wacc_res["wacc"] - 0.005, term_g + 0.005, terminal_method="gordon", **common_dcf)
    try:
        rev_g = dcf.implied_terminal_growth(ref_price, fc_runs["Base"].fcff["fcff"], wacc_res["wacc"], **common_dcf)
        rev_g_str = f"{rev_g:.2%}"
    except ValueError:
        rev_g = np.nan
        rev_g_str = "N/A (Market price implies g >= WACC / higher duration)"
    sens_grid = dcf.sensitivity_wacc_growth(fc_runs["Base"].fcff["fcff"], wacc_res["wacc"], term_g, **common_dcf)

    def _row(label: str, w: float, g: float, r: dict) -> dict:
        return {
            "methodology": label,
            "status": "PROVISIONAL_INDIA_ERP_AND_VPM",
            "wacc": round(w, 4),
            "terminal_g": g,
            "pv_fcff_inr_m": round(r["pv_fcff"], 1),
            "pv_tv_inr_m": round(r["pv_terminal"], 1),
            "tv_share_of_ev": round(r["terminal_value_share"], 4),
            "ev_inr_m": round(r["enterprise_value"], 1),
            "net_debt_inr_m": round(net_debt_inr, 1),
            "equity_inr_m": round(r["equity_value"], 1),
            "value_per_share_inr": round(r["value_per_share"], 2),
            "market_price_inr": round(ref_price, 2),
        }

    pd.DataFrame([
        _row("Gordon Growth (Base, INR)", wacc_res["wacc"], term_g, dcf_gordon),
        _row("Value Driver (RONIC 35%, INR)", wacc_res["wacc"], term_g, dcf_vd),
        _row("Bear Case (INR)", wacc_res["wacc"] + 0.005, term_g - 0.005, dcf_bear),
        _row("Bull Case (INR)", wacc_res["wacc"] - 0.005, term_g + 0.005, dcf_bull),
    ]).to_csv(val_dir / "dcf_summary.csv", index=False)
    sens_grid.to_csv(val_dir / "dcf_sensitivity.csv")

    (val_dir / "valuation_report.md").write_text(
        f"""# HINDUSTAN UNILEVER LIMITED (HINDUNILVR.NS) — INR VALUATION REPORT (IND AS 116) [PROVISIONAL]

**Status:** **PROVISIONAL** (Forward VPM assumptions & India ERP `6.50%` are explicit analyst/provisional inputs).  
**Valuation Date:** {val_date} | **Reference Price:** ₹{ref_price:,.2f} | **Diluted Shares:** {shares_m:,.2f}M | **Market Cap:** ₹{mkt_cap:,.1f}M  
**Accounting Basis:** Ind AS 116 (lease liabilities ₹{latest['lease_liabilities']:,.1f}M included in debt; cash & STI ₹{cash_sti_inr:,.1f}M; net debt ₹{net_debt_inr:,.1f}M — net cash position).  
**Cost of Capital (INR):** India 10Y G-Sec Rf = {rf_inr:.2%} (`INDIRLTLT01STM`), 5Y Weekly Blume Beta vs `^NSEI` = {beta_stats['beta_blume']:.3f}, Provisional India ERP = {mkt_cfg['equity_risk_premium']:.2%}, **WACC = {wacc_res['wacc']:.2%}**.  
**Base Gordon Growth Implied Value:** **₹{dcf_gordon['value_per_share']:,.2f}/share** (Reverse-DCF implied `g` = {rev_g_str}; TV share = {dcf_gordon['terminal_value_share']:.1%}).  
**Value Driver (RONIC 35%):** **₹{dcf_vd['value_per_share']:,.2f}/share** | **Bear:** **₹{dcf_bear['value_per_share']:,.2f}/share** | **Bull:** **₹{dcf_bull['value_per_share']:,.2f}/share**.
""",
        encoding="utf-8",
    )

    # ── 5. Market Intelligence & FMCG Peer Benchmarking ──────────────────
    px_map = {"HINDUNILVR.NS": hul_px, "^NSEI": nifty_px, "^GSPC": sp_px}
    panel = mi.align_price_panel(px_map, col="Adj Close", start=cfg["history_start"], end=as_of)
    d_ret = mi.compute_returns_panel(panel, freq="D")
    w_ret = mi.compute_returns_panel(panel, freq="W")
    rf_daily_s = pd.Series(rf_inr / 252.0, index=d_ret.index)
    risk_rows = []
    for t_name in ["HINDUNILVR.NS", "^NSEI", "^GSPC"]:
        b_v = md.estimate_beta(w_ret[t_name], w_ret[cfg["benchmark"]], years=5)["beta_raw"] if t_name != cfg["benchmark"] else 1.0
        rm = mi.risk_metrics(d_ret[t_name], rf_series=rf_daily_s, beta=b_v, periods_per_year=252)
        rm["ticker"] = t_name
        rm["beta_vs_benchmark"] = round(b_v, 4)
        risk_rows.append(rm)
    pd.DataFrame(risk_rows).to_csv(mi_dir / "risk_metrics.csv", index=False)

    fig, ax = plt.subplots(figsize=(9, 4.5))
    for label, s in px_map.items():
        cs = s["Close"]
        norm_s = (cs / cs.iloc[0]) * 100.0
        ax.plot(norm_s.index, norm_s.values, label=label)
    ax.set_title("HINDUNILVR.NS vs NIFTY 50 & S&P 500 (2014–2026, Indexed = 100)")
    ax.set_ylabel("Indexed Price")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(mi_dir / "01_hul_cumulative_returns.png", dpi=140)
    plt.close(fig)

    # FMCG Economics & Input Cost Chart
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.plot(fmcg_econ.index, fmcg_econ["gross_margin"] * 100, marker="o", label="Gross Margin (%)")
    ax.plot(fmcg_econ.index, fmcg_econ["ebit_margin"] * 100, marker="s", label="EBIT Margin (%)")
    ax.plot(fmcg_econ.index, fmcg_econ["ap_pct_revenue"] * 100, marker="^", label="A&P % Revenue")
    ax.set_title("Hindustan Unilever (HINDUNILVR.NS) Margin & A&P Stability (FY2023–FY2026)")
    ax.set_ylabel("% of Revenue")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(ind_dir / "02_hul_fmcg_margins_chart.png", dpi=140)
    plt.close(fig)

    _build_fmcg_peers(hist, ind_dir)

    print(f"Hindustan Unilever (HINDUNILVR.NS) Phase 6 pipeline complete -> {hul_dir}")
    print(f"  INR WACC: {wacc_res['wacc']:.2%} | Base Gordon DCF: INR {dcf_gordon['value_per_share']:,.2f}/sh vs Market INR {ref_price:,.2f}")


if __name__ == "__main__":
    main()
