"""
Unified Multi-Company Pipeline Runner for Microsoft (MSFT, US GAAP, USD).

Reuses frozen erp_core engines + erp_core.business_models.technology without
modifying any Phase 1-5 core modules or Nike/Adidas outputs.
All Microsoft outputs are isolated in data/processed/msft/.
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
    peer_benchmarking as pb,
)
from erp_core.business_models.common import build_peer_long_rows_from_yf
from erp_core.business_models.technology import (
    analyze_technology_economics,
    compute_rd_capitalization_adjustment,
    build_tech_forecast_drivers,
)
from src.fundamentals.msft_normalization import build_msft_normalized

TECH_PEER_META = {
    "GOOGL": ("Alphabet Inc.", "Diversified Cloud / Digital Advertising", "US_GAAP", "USD", 12),
    "AMZN": ("Amazon.com, Inc.", "Cloud Infrastructure (AWS) / E-Commerce", "US_GAAP", "USD", 12),
    "ORCL": ("Oracle Corporation", "Enterprise Database & Cloud Infrastructure", "US_GAAP", "USD", 5),
    "CRM": ("Salesforce, Inc.", "Enterprise SaaS (CRM)", "US_GAAP", "USD", 1),
    "ADBE": ("Adobe Inc.", "Creative & Digital Experience SaaS", "US_GAAP", "USD", 11),
}


def _build_tech_peers(msft_hist: pd.DataFrame, ind_dir: Path) -> pd.DataFrame:
    rows: list[dict] = []
    # Include MSFT latest 2 FYs as subject rows in long normalized schema
    for fy in (2025, 2026):
        m = msft_hist.loc[fy]
        for metric_name in ("revenue", "cost_of_revenue", "gross_profit", "sga", "operating_income",
                            "net_income", "da", "inventory", "receivables", "accounts_payable"):
            val = float(m[metric_name]) if pd.notna(m[metric_name]) else np.nan
            rows.append({
                "ticker": "MSFT", "company_name": "Microsoft Corporation", "peer_group": "subject",
                "fiscal_year": fy, "period_end": f"{fy}-06-30",
                "accounting_basis": "US_GAAP_ASC842", "lease_treatment": "ASC_842_ex_debt",
                "comparability_flag": "us_gaap_fye_june", "local_currency": "USD",
                "metric_name": metric_name, "value_local_m": val, "value_usd_m": val,
                "value_status": "reported" if pd.notna(val) else "unavailable",
                "source_url": "https://data.sec.gov/api/xbrl/companyfacts/CIK0000789019.json",
            })

    cache_dir = ROOT / "data/external/industry"
    cache_dir.mkdir(parents=True, exist_ok=True)
    for tk, (cname, sub, acct, curr, fym) in TECH_PEER_META.items():
        is_p = cache_dir / f"{tk}_income_stmt_raw.csv"
        bs_p = cache_dir / f"{tk}_balance_sheet_raw.csv"
        cf_p = cache_dir / f"{tk}_cashflow_raw.csv"
        if not (is_p.exists() and bs_p.exists() and cf_p.exists()):
            tkr = yf.Ticker(tk)
            tkr.income_stmt.to_csv(is_p)
            tkr.balance_sheet.to_csv(bs_p)
            tkr.cashflow.to_csv(cf_p)
        inc = pd.read_csv(is_p, index_col=0)
        bs = pd.read_csv(bs_p, index_col=0)
        cf = pd.read_csv(cf_p, index_col=0)
        pgroup = "direct_cloud_software" if tk in ("ORCL", "CRM", "ADBE") else "hyperscaler_diversified"
        rows.extend(build_peer_long_rows_from_yf(
            ticker=tk, company_name=cname, peer_group=pgroup,
            accounting_basis="US_GAAP_ASC842", lease_treatment="ASC_842",
            comparability_flag=f"us_gaap_fye_m{fym}_{sub.lower().replace(' ', '_')}",
            local_currency=curr, inc=inc, bs=bs, cf=cf, fx_to_usd=1.0, max_years=2,
        ))

    norm_peers = pd.DataFrame(rows)
    norm_peers.to_csv(ind_dir / "tech_peer_normalized.csv", index=False)
    sel = pb.select_peers(norm_peers, subject_ticker="MSFT")
    bench = pb.compute_peer_metrics(sel)
    bench.to_csv(ind_dir / "tech_peer_benchmarking.csv", index=False)
    return bench


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config/MSFT.yaml").read_text(encoding="utf-8"))
    ticker = cfg["ticker"]
    as_of = cfg["as_of"]
    val_date = cfg["valuation_date"]
    mkt_cfg = cfg["market"]
    fcfg = cfg["forecast"]

    msft_dir = ROOT / "data/processed/msft"
    fc_dir = msft_dir / "forecasting"
    val_dir = msft_dir / "valuation"
    mi_dir = msft_dir / "market_intelligence"
    ind_dir = msft_dir / "industry"
    for d in (msft_dir, fc_dir, val_dir, mi_dir, ind_dir):
        d.mkdir(parents=True, exist_ok=True)

    # ── 1. SEC EDGAR Normalization & Technology Disclosures ──────────────
    _, hist, tech_disc = build_msft_normalized()
    latest = hist.iloc[-1]

    # ── 2. Universal Performance + Technology Business-Model Analytics ───
    perf_res = perf.run_performance(hist, include_leases_in_debt=bool(cfg["include_leases_in_debt"]))
    for name in ("derived", "ratios", "dupont", "growth", "working_capital", "cash_flow_quality", "summary"):
        obj = perf_res[name]
        if isinstance(obj, pd.DataFrame):
            obj.to_csv(msft_dir / f"performance_{name}.csv", index=True)

    tech_econ = analyze_technology_economics(hist, tech_disc)
    tech_econ.to_csv(msft_dir / "tech_economics.csv", index=True)

    rd_bridge = compute_rd_capitalization_adjustment(hist, tech_disc["rd_expense"], amort_years=5)
    rd_bridge.to_csv(msft_dir / "rd_capitalization_reconciliation.csv", index=True)

    # Document SEC CompanyFacts dimensional segment limitation transparently
    pd.DataFrame([
        {
            "disclosure_item": "Segment Revenue & Operating Income (PBP / IC / MPC)",
            "status": "unavailable_in_companyfacts_json",
            "limitation": "SEC CompanyFacts API flattens non-dimensional XBRL facts; segment-level PBP, Intelligent Cloud, and MPC splits require 10-K HTML/iXBRL dimensional extraction.",
            "mitigation": "Consolidated US GAAP R&D, S&M, G&A, SBC, Contract Liabilities, and RPO ($684.0B) are ingested directly from SEC 10-K CompanyFacts without fabricating segment splits.",
        }
    ]).to_csv(ind_dir / "msft_segment_limitations.csv", index=False)

    # ── 3. Technology-Driver 3-Statement Forecast (FY2027E-FY2031E) ──────
    sc_cfg = fcfg["scenarios"]
    fc_runs = {}
    for sc_name, sc_params in sc_cfg.items():
        asm = build_tech_forecast_drivers(horizon=int(fcfg["horizon"]), **sc_params)
        res = fc.run_forecast(hist, asm)
        assert res.max_balance_error < 1e-4, f"MSFT {sc_name} BS error: {res.max_balance_error}"
        fc_runs[sc_name] = res

    pd.concat([r.income.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "forecast_income_statement.csv", index=False)
    pd.concat([r.balance.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "forecast_balance_sheet.csv", index=False)
    pd.concat([r.cashflow.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "forecast_cash_flow.csv", index=False)
    pd.concat([r.fcff.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True).to_csv(fc_dir / "fcff_schedule.csv", index=False)

    # ── 4. Market Data, WACC & DCF Valuation (USD) ───────────────────────
    price_cache = ROOT / "data/raw/prices"
    msft_px_raw = md.get_prices(ticker, start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    ixic_px_raw = md.get_prices(cfg["benchmark"], start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    sp_px_raw = md.get_prices("^GSPC", start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    msft_px, _ = mi.validate_price_df(msft_px_raw, ticker, as_of=as_of)
    ixic_px, _ = mi.validate_price_df(ixic_px_raw, cfg["benchmark"], as_of=as_of)
    sp_px, _ = mi.validate_price_df(sp_px_raw, "^GSPC", as_of=as_of)

    ref_price = float(msft_px.loc[pd.Timestamp(as_of), "Close"])
    shares_m = float(mkt_cfg["shares_override_m"])
    mkt_cap = ref_price * shares_m

    msft_w = md.to_returns(msft_px[msft_px.index >= mkt_cfg["beta_start"]], freq="W")
    ixic_w = md.to_returns(ixic_px[ixic_px.index >= mkt_cfg["beta_start"]], freq="W")
    beta_stats = md.estimate_beta(msft_w, ixic_w, years=5)

    debt_usd = float(latest["current_debt"] + latest["long_term_debt"])
    cash_sti_usd = float(latest["cash"] + latest["short_term_investments"])
    net_debt_usd = debt_usd - cash_sti_usd
    rf_usd = float(mkt_cfg["risk_free_fallback"])

    wacc_res = dcf.wacc(dcf.WACCInputs(
        risk_free=rf_usd,
        beta=float(beta_stats["beta_blume"]),
        equity_risk_premium=float(mkt_cfg["equity_risk_premium"]),
        pre_tax_cost_of_debt=float(mkt_cfg["pre_tax_cost_of_debt"]),
        tax_rate=float(sc_cfg["Base"]["tax_rate"]),
        market_cap=mkt_cap,
        debt=debt_usd,
    ))

    term_g = float(fcfg["terminal_growth"])
    common_dcf = dict(
        valuation_date=val_date,
        fy_end_month=int(cfg["fy_end_month"]),
        label_offset=int(cfg["fy_label_offset"]),
        net_debt=net_debt_usd,
        shares_m=shares_m,
        mid_year=True,
    )
    dcf_gordon = dcf.dcf_from_forecast(fc_runs["Base"], wacc_res["wacc"], term_g, terminal_method="gordon", **common_dcf)
    dcf_vd = dcf.dcf_from_forecast(fc_runs["Base"], wacc_res["wacc"], term_g, terminal_method="value_driver", ronic=float(fcfg["ronic"]), **common_dcf)
    dcf_bear = dcf.dcf_from_forecast(fc_runs["Bear"], wacc_res["wacc"] + 0.005, term_g - 0.005, terminal_method="gordon", **common_dcf)
    dcf_bull = dcf.dcf_from_forecast(fc_runs["Bull"], wacc_res["wacc"] - 0.005, term_g + 0.005, terminal_method="gordon", **common_dcf)
    rev_g = dcf.implied_terminal_growth(ref_price, fc_runs["Base"].fcff["fcff"], wacc_res["wacc"], **common_dcf)
    sens_grid = dcf.sensitivity_wacc_growth(fc_runs["Base"].fcff["fcff"], wacc_res["wacc"], term_g, **common_dcf)

    # SBC-adjusted FCFF sensitivity (treating forecast SBC as real cash-equivalent dilution cost)
    fcff_ex_sbc = fc_runs["Base"].fcff["fcff"] - fc_runs["Base"].cashflow["sbc"]
    dcf_ex_sbc = dcf.value_dcf(fcff_ex_sbc, wacc_res["wacc"], term_g, terminal_method="gordon", **common_dcf)

    def _row(label: str, w: float, g: float, r: dict) -> dict:
        return {
            "methodology": label,
            "wacc": round(w, 4),
            "terminal_g": g,
            "pv_fcff_usd_m": round(r["pv_fcff"], 1),
            "pv_tv_usd_m": round(r["pv_terminal"], 1),
            "tv_share_of_ev": round(r["terminal_value_share"], 4),
            "ev_usd_m": round(r["enterprise_value"], 1),
            "net_debt_usd_m": round(net_debt_usd, 1),
            "equity_usd_m": round(r["equity_value"], 1),
            "value_per_share_usd": round(r["value_per_share"], 2),
            "market_price_usd": round(ref_price, 2),
        }

    pd.DataFrame([
        _row("Gordon Growth (Base, USD)", wacc_res["wacc"], term_g, dcf_gordon),
        _row("Gordon Growth (Base ex-SBC Proxy, USD)", wacc_res["wacc"], term_g, dcf_ex_sbc),
        _row("Value Driver (RONIC 25%, USD)", wacc_res["wacc"], term_g, dcf_vd),
        _row("Bear Case (USD)", wacc_res["wacc"] + 0.005, term_g - 0.005, dcf_bear),
        _row("Bull Case (USD)", wacc_res["wacc"] - 0.005, term_g + 0.005, dcf_bull),
    ]).to_csv(val_dir / "dcf_summary.csv", index=False)
    sens_grid.to_csv(val_dir / "dcf_sensitivity.csv")

    t26 = tech_econ.loc[2026]
    (val_dir / "valuation_report.md").write_text(
        f"""# MICROSOFT CORPORATION (MSFT) — USD VALUATION REPORT (US GAAP)

**Valuation Date:** {val_date} | **Reference Price:** ${ref_price:.2f} | **Diluted Shares:** {shares_m:,.1f}M | **Market Cap:** ${mkt_cap:,.1f}M  
**Accounting Basis:** US GAAP (ASC 842; financial debt ${debt_usd:,.1f}M, cash & STI ${cash_sti_usd:,.1f}M, net debt ${net_debt_usd:,.1f}M; operating lease liabilities ${latest['lease_liabilities']:,.1f}M tracked separately).  
**Cost of Capital (USD):** US 10Y Treasury Rf = {rf_usd:.2%} (`DGS10`), 5Y Weekly Blume Beta vs `^IXIC` = {beta_stats['beta_blume']:.3f}, US ERP = {mkt_cfg['equity_risk_premium']:.2%}, **WACC = {wacc_res['wacc']:.2%}**.  
**Base Gordon Growth Implied Value:** **${dcf_gordon['value_per_share']:.2f}/share** (Reverse-DCF implied `g` = {rev_g:.2%}; TV share = {dcf_gordon['terminal_value_share']:.1%}).  
**SBC-Adjusted Gordon Growth (FCFF - SBC):** **${dcf_ex_sbc['value_per_share']:.2f}/share** (FY2026 SBC = ${t26['sbc']:,.1f}M or {t26['sbc_pct_revenue']:.2%} of rev; FCF ex-SBC margin = {t26['fcf_ex_sbc_margin']:.2%}).  
**Value Driver (RONIC 25%):** **${dcf_vd['value_per_share']:.2f}/share** | **Bear:** **${dcf_bear['value_per_share']:.2f}/share** | **Bull:** **${dcf_bull['value_per_share']:.2f}/share**.
""",
        encoding="utf-8",
    )

    # ── 5. Market Intelligence & Peer Benchmarking ───────────────────────
    px_map = {"MSFT": msft_px, "^IXIC": ixic_px, "^GSPC": sp_px}
    panel = mi.align_price_panel(px_map, col="Adj Close", start=cfg["history_start"], end=as_of)
    d_ret = mi.compute_returns_panel(panel, freq="D")
    w_ret = mi.compute_returns_panel(panel, freq="W")
    rf_daily_s = pd.Series(rf_usd / 252.0, index=d_ret.index)
    risk_rows = []
    for t_name in ["MSFT", "^IXIC", "^GSPC"]:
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
    ax.set_title("MSFT vs Benchmarks (2014–2026, Indexed = 100)")
    ax.set_ylabel("Indexed Price")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(mi_dir / "01_msft_cumulative_returns.png", dpi=140)
    plt.close(fig)

    # Tech Economics Chart (RPO & CapEx vs FCF)
    fig, ax = plt.subplots(figsize=(9, 4.5))
    ax.bar(tech_econ.index - 0.15, tech_econ["fcf"] / 1e3, width=0.3, label="FCF ($B)")
    ax.bar(tech_econ.index + 0.15, tech_econ["fcf_ex_sbc"] / 1e3, width=0.3, label="FCF ex-SBC ($B)")
    ax.plot(tech_econ.index, tech_econ["rpo"] / 1e4, color="crimson", marker="o", label="RPO ($10B scale)")
    ax.set_title("Microsoft (MSFT) Cash Flow Quality vs RPO Backlog (FY2020–FY2026)")
    ax.legend()
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(ind_dir / "02_msft_tech_economics_chart.png", dpi=140)
    plt.close(fig)

    _build_tech_peers(hist, ind_dir)

    print(f"Microsoft (MSFT) Phase 6 pipeline complete -> {msft_dir}")
    print(f"  USD WACC: {wacc_res['wacc']:.2%} | Base Gordon DCF: ${dcf_gordon['value_per_share']:.2f}/sh | Ex-SBC: ${dcf_ex_sbc['value_per_share']:.2f}/sh vs Market ${ref_price:.2f}")


if __name__ == "__main__":
    main()
