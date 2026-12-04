"""
Unified Multi-Company Pipeline Runner for Adidas (ADS.DE, IFRS 16, EUR).

Reuses frozen/validated erp_core engines without modifying any Phase 1-4 core
module or touching Nike (NKE) data/outputs. All Adidas outputs are isolated in
data/processed/ads/.
"""
from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import (
    performance as perf,
    forecast as fc,
    dcf,
    market_data as md,
    market_intel as mi,
    event_study as es,
    macro as mc,
    peer_benchmarking as pb,
    industry_metrics as im,
    forecast_bridge as fb,
)
from src.fundamentals.ads_normalization import build_ads_normalized


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config/ADS.yaml").read_text(encoding="utf-8"))
    ticker = cfg["ticker"]
    as_of = cfg["as_of"]
    val_date = cfg["valuation_date"]
    mkt_cfg = cfg["market"]
    fcfg = cfg["forecast"]
    today = dt.date.today().isoformat()

    ads_dir = ROOT / "data/processed/ads"
    fc_dir = ads_dir / "forecasting"
    val_dir = ads_dir / "valuation"
    mi_dir = ads_dir / "market_intelligence"
    ind_dir = ads_dir / "industry"
    for d in (ads_dir, fc_dir, val_dir, mi_dir, ind_dir):
        d.mkdir(parents=True, exist_ok=True)

    # ── 1. Ingestion & Normalization (EUR, IFRS 16) ──────────────────────
    _, hist = build_ads_normalized()
    latest = hist.iloc[-1]

    # ── 2. Phase 1: Historical Financial Performance (include_leases_in_debt=True for IFRS 16) ─
    perf_res = perf.run_performance(hist, include_leases_in_debt=bool(cfg["include_leases_in_debt"]))
    for name in ("derived", "ratios", "dupont", "growth", "working_capital", "cash_flow_quality", "summary"):
        obj = perf_res[name]
        if isinstance(obj, pd.DataFrame):
            obj.to_csv(ads_dir / f"performance_{name}.csv", index=True)

    # ── 3. Phase 2: 3-Statement Forecast (EUR, FY2026E-FY2030E) ──────────
    sc_cfg = fcfg["scenarios"]
    scenarios = {
        sc_name: fc.Assumptions(horizon=int(fcfg["horizon"]), **sc_params)
        for sc_name, sc_params in sc_cfg.items()
    }
    fc_runs = {name: fc.run_forecast(hist, asm) for name, asm in scenarios.items()}
    for name, res in fc_runs.items():
        assert res.max_balance_error < 1e-5, f"ADS {name} BS error: {res.max_balance_error}"

    inc_df = pd.concat([r.income.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True)
    bs_df = pd.concat([r.balance.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True)
    cf_df = pd.concat([r.cashflow.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True)
    fcff_df = pd.concat([r.fcff.assign(scenario=k).reset_index() for k, r in fc_runs.items()], ignore_index=True)
    inc_df.to_csv(fc_dir / "forecast_income_statement.csv", index=False)
    bs_df.to_csv(fc_dir / "forecast_balance_sheet.csv", index=False)
    cf_df.to_csv(fc_dir / "forecast_cash_flow.csv", index=False)
    fcff_df.to_csv(fc_dir / "fcff_schedule.csv", index=False)

    # ── 4. Phase 1/2 Valuation: EUR WACC & DCF ───────────────────────────
    price_cache = ROOT / "data/raw/prices"
    ads_px_raw = md.get_prices(ticker, start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    dax_px_raw = md.get_prices(cfg["benchmark"], start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    ads_px, _ = mi.validate_price_df(ads_px_raw, ticker, as_of=as_of)
    dax_px, _ = mi.validate_price_df(dax_px_raw, cfg["benchmark"], as_of=as_of)

    ref_price = float(ads_px.loc[pd.Timestamp(as_of), "Close"])
    assert abs(ref_price - float(mkt_cfg["price"])) < 0.01
    shares_m = float(mkt_cfg["shares_override_m"])
    mkt_cap_eur = ref_price * shares_m

    ads_w = md.to_returns(ads_px[ads_px.index >= mkt_cfg["beta_start"]], freq="W")
    dax_w = md.to_returns(dax_px[dax_px.index >= mkt_cfg["beta_start"]], freq="W")
    beta_stats = md.estimate_beta(ads_w, dax_w, years=5)

    # IFRS 16 debt includes lease liabilities (consistent with IFRS 16 EBITDA/FCFF)
    debt_eur = float(latest["current_debt"] + latest["long_term_debt"] + latest["lease_liabilities"])
    cash_sti_eur = float(latest["cash"] + latest["short_term_investments"])
    net_debt_eur = debt_eur - cash_sti_eur
    rf_eur = float(mkt_cfg["risk_free_fallback"])
    tax_rate = float(sc_cfg["Base"]["tax_rate"])

    wacc_res = dcf.wacc(dcf.WACCInputs(
        risk_free=rf_eur,
        beta=float(beta_stats["beta_blume"]),
        equity_risk_premium=float(mkt_cfg["equity_risk_premium"]),
        pre_tax_cost_of_debt=float(mkt_cfg["pre_tax_cost_of_debt"]),
        tax_rate=tax_rate,
        market_cap=mkt_cap_eur,
        debt=debt_eur,
    ))

    term_g = float(fcfg["terminal_growth"])
    common_dcf = dict(
        valuation_date=val_date,
        fy_end_month=int(cfg["fy_end_month"]),
        label_offset=int(cfg["fy_label_offset"]),
        net_debt=net_debt_eur,
        shares_m=shares_m,
        mid_year=True,
    )
    dcf_gordon = dcf.dcf_from_forecast(fc_runs["Base"], wacc_res["wacc"], term_g, terminal_method="gordon", **common_dcf)
    dcf_vd = dcf.dcf_from_forecast(fc_runs["Base"], wacc_res["wacc"], term_g, terminal_method="value_driver", ronic=float(fcfg["ronic"]), **common_dcf)
    dcf_bear = dcf.dcf_from_forecast(fc_runs["Bear"], wacc_res["wacc"] + 0.005, term_g - 0.005, terminal_method="gordon", **common_dcf)
    dcf_bull = dcf.dcf_from_forecast(fc_runs["Bull"], wacc_res["wacc"] - 0.005, term_g + 0.005, terminal_method="gordon", **common_dcf)
    rev_g = dcf.implied_terminal_growth(ref_price, fc_runs["Base"].fcff["fcff"], wacc_res["wacc"], **common_dcf)
    sens_grid = dcf.sensitivity_wacc_growth(fc_runs["Base"].fcff["fcff"], wacc_res["wacc"], term_g, **common_dcf)

    # Method A Diagnostic: maintenance-neutral lease reinvestment (CapEx + Implied Lease Maintenance = D&A)
    base_fcff_tbl = fc_runs["Base"].fcff
    fcff_method_a = base_fcff_tbl["nopat"] + base_fcff_tbl["da"] - base_fcff_tbl["da"] - base_fcff_tbl["d_nwc"]
    diag_gordon = dcf.value_dcf(
        fcff_method_a, wacc_res["wacc"], term_g, terminal_method="gordon", **common_dcf
    )
    diag_vd = dcf.value_dcf(
        fcff_method_a,
        wacc_res["wacc"],
        term_g,
        terminal_method="value_driver",
        ronic=float(fcfg["ronic"]),
        terminal_nopat=float(base_fcff_tbl["nopat"].iloc[-1]),
        **common_dcf,
    )
    diag_rev_g = dcf.implied_terminal_growth(ref_price, fcff_method_a, wacc_res["wacc"], **common_dcf)

    def _dcf_row(label: str, w: float, g: float, res: dict, status: str) -> dict:
        return {
            "methodology": label,
            "status": status,
            "wacc": round(w, 4),
            "terminal_g": g,
            "pv_fcff_eur_m": round(res["pv_fcff"], 1),
            "pv_tv_eur_m": round(res["pv_terminal"], 1),
            "tv_share_of_ev": round(res["terminal_value_share"], 4),
            "ev_eur_m": round(res["enterprise_value"], 1),
            "net_debt_eur_m": round(net_debt_eur, 1),
            "equity_eur_m": round(res["equity_value"], 1),
            "value_per_share_eur": round(res["value_per_share"], 2),
            "market_price_eur": ref_price,
        }

    dcf_sum_df = pd.DataFrame([
        _dcf_row("Gordon Growth (Base, EUR)", wacc_res["wacc"], term_g, dcf_gordon, "PROVISIONAL_UNADJUSTED_IFRS16"),
        _dcf_row("Value Driver (RONIC 14%, EUR)", wacc_res["wacc"], term_g, dcf_vd, "PROVISIONAL_UNADJUSTED_IFRS16"),
        _dcf_row("Bear Case (EUR)", wacc_res["wacc"] + 0.005, term_g - 0.005, dcf_bear, "PROVISIONAL_UNADJUSTED_IFRS16"),
        _dcf_row("Bull Case (EUR)", wacc_res["wacc"] - 0.005, term_g + 0.005, dcf_bull, "PROVISIONAL_UNADJUSTED_IFRS16"),
        _dcf_row("Method A Diagnostic Gordon (CapEx+Lease=D&A, EUR)", wacc_res["wacc"], term_g, diag_gordon, "PROVISIONAL_DIAGNOSTIC_METHOD_A"),
        _dcf_row("Method A Diagnostic Value Driver (RONIC 14%, EUR)", wacc_res["wacc"], term_g, diag_vd, "PROVISIONAL_DIAGNOSTIC_METHOD_A"),
    ])
    dcf_sum_df.to_csv(val_dir / "dcf_summary.csv", index=False)
    sens_grid.to_csv(val_dir / "dcf_sensitivity.csv")

    fin_debt_eur = float(latest["current_debt"] + latest["long_term_debt"])
    (val_dir / "valuation_report.md").write_text(
        f"""# ADIDAS AG (ADS.DE) — EUR VALUATION REPORT (IFRS 16) [PROVISIONAL]

**Status:** **PROVISIONAL** (Pending empirical IFRS 16 ROU asset additions & ROU depreciation from Adidas Annual Report Lease Note; provisional Germany ERP `4.75%` and EUR debt yield `4.20%`).  
**Valuation Date:** {val_date} | **Reference Price:** €{ref_price:.2f} | **Diluted Shares:** {shares_m:.2f}M | **Market Cap:** €{mkt_cap_eur:,.1f}M  
**Accounting Basis:** IFRS 16 (financial debt €{fin_debt_eur:,.1f}M + lease liabilities €{latest['lease_liabilities']:,.1f}M = total debt incl. leases €{debt_eur:,.1f}M; net debt €{net_debt_eur:,.1f}M).  
**Cost of Capital (EUR):** German 10Y Bund Rf = {rf_eur:.3%} (`IRLTLT01DEM156N`), 5Y Weekly Blume Beta vs `^GDAXI` = {beta_stats['beta_blume']:.3f} (Raw = {beta_stats['beta_raw']:.3f}), Provisional Germany ERP = {mkt_cfg['equity_risk_premium']:.2%}, Cost of Equity = {wacc_res['cost_of_equity']:.2%}, After-Tax Cost of Debt = {wacc_res['after_tax_cost_of_debt']:.2%}, **WACC = {wacc_res['wacc']:.2%}**.  
**Original Unadjusted Gordon Growth (D&A > CapEx):** **€{dcf_gordon['value_per_share']:.2f}/share** (`PROVISIONAL_UNADJUSTED_IFRS16`; Reverse-DCF implied `g` = {rev_g:.2%}; Value Driver = **€{dcf_vd['value_per_share']:.2f}/share**; Bear = **€{dcf_bear['value_per_share']:.2f}/share**; Bull = **€{dcf_bull['value_per_share']:.2f}/share**).  
**Method A Maintenance-Neutral Diagnostic (`CapEx + Lease Maint. = D&A`):** **€{diag_gordon['value_per_share']:.2f}/share** (`PROVISIONAL_DIAGNOSTIC_METHOD_A`; Reverse-DCF implied `g` = {diag_rev_g:.2%}; Value Driver = **€{diag_vd['value_per_share']:.2f}/share**).
""",
        encoding="utf-8",
    )

    # ── 5. Phase 3: Market Intelligence (ADS.DE vs ^GDAXI) ───────────────
    sp_px_raw = md.get_prices("^GSPC", start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    sp_px, _ = mi.validate_price_df(sp_px_raw, "^GSPC", as_of=as_of)
    panel = mi.align_price_panel({"ADS.DE": ads_px, "^GDAXI": dax_px, "^GSPC": sp_px}, col="Adj Close", start=cfg["history_start"], end=as_of)
    d_ret = mi.compute_returns_panel(panel, freq="D")
    w_ret = mi.compute_returns_panel(panel, freq="W")
    m_ret = mi.compute_returns_panel(panel, freq="M")

    ez3m, _ = mc.fetch_fred_series(mkt_cfg["rf_short_series_fred"], cache_dir=ROOT / "data/raw/macro", max_age_days=30)
    rf_eur_d = mc.build_daily_rf_series(ez3m, d_ret.index, periods_per_year=252)

    risk_rows = []
    for t_name in ["ADS.DE", "^GDAXI", "^GSPC"]:
        b_v = md.estimate_beta(w_ret[t_name], w_ret["^GDAXI"], years=20)["beta_raw"] if t_name != "^GDAXI" else 1.0
        rm = mi.risk_metrics(d_ret[t_name], rf_series=rf_eur_d, beta=b_v, periods_per_year=252)
        rm["ticker"] = t_name
        rm["beta_vs_dax"] = round(b_v, 4)
        risk_rows.append(rm)
    pd.DataFrame(risk_rows).to_csv(mi_dir / "risk_metrics.csv", index=False)

    dd_ads = mi.drawdown_table(ads_px["Adj Close"], is_return=False, top_n=10)
    dd_ads.to_csv(mi_dir / "drawdown_analysis.csv", index=False)
    rb1 = mi.rolling_beta(w_ret["ADS.DE"], w_ret["^GDAXI"], window=52)
    rb1.to_csv(mi_dir / "rolling_beta_1y.csv")

    # Euro + Global Macro correlations with BH FDR
    macro_chg = {}
    for sid, tr in [("IRLTLT01DEM156N", "diff"), ("IR3TIB01EZM156N", "diff"), ("DEXUSEU", "pct_change"), ("DCOILWTICO", "pct_change"), ("PCOTTINDUSDM", "pct_change"), ("RSCCAS", "pct_change")]:
        s_m, _ = mc.fetch_fred_series(sid, cache_dir=ROOT / "data/raw/macro", max_age_days=30)
        if s_m is not None:
            macro_chg[sid] = mc.align_and_transform_macro(s_m[s_m.index <= pd.Timestamp(as_of)], transform=tr)
    ms_ads = mc.macro_sensitivity_table(m_ret["ADS.DE"], macro_chg, lags=(0, 1, 3), as_of=as_of)
    ms_ads.to_csv(mi_dir / "macro_sensitivity.csv", index=False)

    # Descriptive Corporate Event Study (non-SEC German issuer)
    ev_df = pd.DataFrame(cfg["corporate_events"])
    ev_df["ticker"] = ticker
    ev_res = es.run_event_study(d_ret["ADS.DE"], d_ret["^GDAXI"], ev_df, ticker=ticker)
    ev_res.to_csv(mi_dir / "event_study_results.csv", index=False)

    # Market Intelligence Charts
    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    cw = (1.0 + d_ret).cumprod() * 100 - 100
    for c in ["ADS.DE", "^GDAXI", "^GSPC"]:
        ax.plot(cw.index, cw[c], label=c)
    ax.set_title("ADS.DE vs ^GDAXI & ^GSPC Cumulative Total Return (2014-2026)")
    ax.set_ylabel("Cumulative Return (%)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(mi_dir / "01_ads_cumulative_returns.png", dpi=150)
    plt.close(fig)

    (mi_dir / "market_intelligence_report.md").write_text(
        f"""# ADIDAS AG (ADS.DE) — MARKET INTELLIGENCE REPORT

**As-Of Date:** {as_of} | **Benchmark:** `^GDAXI` (DAX) | **Risk-Free:** `IR3TIB01EZM156N` (EUR 3M Interbank)  
**Note:** Adidas is a German XETRA/IFRS issuer (not a US SEC 8-K Item 2.02 filer); event studies cover major descriptive corporate/trade announcements only.

- **2014–2026 Annualized Return:** {risk_rows[0]['ann_return']:.2%} | **Volatility:** {risk_rows[0]['ann_vol']:.2%} | **Sharpe (EUR 3M):** {risk_rows[0]['sharpe']:.3f} | **Max Drawdown:** {risk_rows[0]['max_drawdown']:.2%}
- **5Y Weekly OLS Beta vs DAX:** {beta_stats['beta_raw']:.3f} (Blume {beta_stats['beta_blume']:.3f})
""",
        encoding="utf-8",
    )

    # ── 6. Phase 4: Industry & Competitive Intelligence (ADS.DE Subject) ─
    norm_all = pd.read_csv(ROOT / "data/processed/nke/industry/normalized_peer_financials.csv")
    bench_all = pb.compute_peer_metrics(norm_all)
    bench_all.to_csv(ind_dir / "peer_financial_benchmarking.csv", index=False)
    grp_ads = pb.summarize_peer_groups(bench_all, subject_ticker="ADS.DE", fiscal_year=2025)
    grp_ads.to_csv(ind_dir / "peer_group_summary.csv", index=False)

    fy25 = bench_all[bench_all["fiscal_year"] == 2025][["ticker", "peer_group", "revenue_usd_m", "accounting_basis"]].dropna()
    sh_ads, hhi_ads = im.compute_tracked_universe_share(fy25, universe_coverage="partial_public_peers")
    sh_ads.to_csv(ind_dir / "market_share_universe.csv", index=False)

    # Adidas-specific sourcing & segments (official Annual Report disclosures)
    ads_sourcing = pd.DataFrame([
        {"fiscal_year": 2024, "product_category": "Footwear", "origin_country": "Vietnam", "share_of_units_pct": 0.41, "disclosure_status": "reported"},
        {"fiscal_year": 2024, "product_category": "Footwear", "origin_country": "Indonesia", "share_of_units_pct": 0.31, "disclosure_status": "reported"},
        {"fiscal_year": 2024, "product_category": "Footwear", "origin_country": "China", "share_of_units_pct": 0.14, "disclosure_status": "reported"},
        {"fiscal_year": 2024, "product_category": "Apparel", "origin_country": "Vietnam", "share_of_units_pct": 0.18, "disclosure_status": "reported"},
        {"fiscal_year": 2024, "product_category": "Apparel", "origin_country": "China", "share_of_units_pct": 0.17, "disclosure_status": "reported"},
    ])
    ads_sourcing.to_csv(ind_dir / "supply_chain_exposure.csv", index=False)

    ads_seg = pd.DataFrame([
        {"dimension": "Geography", "segment_name": "Europe", "fiscal_year": 2024, "revenue_local_m": 7551.0, "data_status": "reported"},
        {"dimension": "Geography", "segment_name": "North America", "fiscal_year": 2024, "revenue_local_m": 5128.0, "data_status": "reported"},
        {"dimension": "Geography", "segment_name": "Greater China", "fiscal_year": 2024, "revenue_local_m": 3459.0, "data_status": "reported"},
        {"dimension": "Geography", "segment_name": "North America", "fiscal_year": 2025, "revenue_local_m": 5087.0, "data_status": "reported"},
        {"dimension": "Geography", "segment_name": "Greater China", "fiscal_year": 2025, "revenue_local_m": 3623.0, "data_status": "reported"},
    ])
    ads_seg.to_csv(ind_dir / "ads_segment_disclosures.csv", index=False)

    ev_ads = pd.DataFrame([
        fb.EvidenceRecord(
            finding_id="ADS-EV-01", source_id="ADS_AR_2025",
            source_url="https://www.adidas-group.com/en/investors/financial-reports/",
            source_name="adidas Annual Report 2025 (EUR 24,811M rev, EUR 2,056M EBIT)",
            publication_date="2026-03-05", retrieval_date=today, observation_date="2025-12-31",
            evidence_type="FACT", evidence_tier="Tier 1 (Audited Annual Report)",
            confidence="High", methodology="Direct IFRS disclosure",
            limitations="Terrace footwear cycle maturity could moderate FY27+ growth",
            financial_transmission_channel="Revenue Growth & Gross Margin",
            relevant_forecast_driver="revenue_growth",
        ).__dict__,
    ])
    ev_ads.to_csv(ind_dir / "industry_evidence_register.csv", index=False)
    br_ads = fb.build_bridge_dataframe([
        fb.BridgeProposal(
            bridge_id="ADS-BR-01", finding_id="ADS-EV-01", target_scenario="Base",
            driver_name="revenue_growth", fiscal_years="2026",
            phase2_baseline_value=0.065, proposed_adjustment=-0.010, proposed_new_value=0.055,
            uncertainty_low=-0.020, uncertainty_high=0.010, confidence="Medium",
            rationale="Post-Terrace cycle normalization sensitivity vs US specialist running competition.",
        )
    ], ev_ads)
    br_ads.to_csv(ind_dir / "forecast_bridge.csv", index=False)

    (ind_dir / "industry_intelligence_report.md").write_text(
        f"""# ADIDAS AG (ADS.DE) — INDUSTRY & COMPETITIVE INTELLIGENCE REPORT

**As-Of Date:** {as_of} | **Subject:** `ADS.DE` (`IFRS 16`, EUR) | **Tracked 9-Company Sample Share (USD):** {float(sh_ads[sh_ads['ticker']=='ADS.DE']['tracked_universe_share'].iloc[0]):.1%} (`tracked_universe_hhi = {hhi_ads['hhi_value']:.1f}`)

- **Peer Context:** `ADS.DE` (`€24,811M` rev, `8.29%` EBIT margin) recovered strongly in FY24–FY25 while `NKE` (`7.99%`) and `PUM.DE` (`-4.90%`) contracted, though trailing `LULU` (`23.67%`) and `DECK` (`23.65%`).
- **Sourcing Concentration:** Footwear manufacturing is `41%` Vietnam, `31%` Indonesia, `14%` China; Apparel is `18%` Vietnam, `17%` China (distinct from `NKE`'s `50%` Vietnam footwear).
- **Non-Destructive Bridge:** `ADS-BR-01` (`PENDING_ANALYST_REVIEW`) proposes a `-100 bps` FY26 revenue sensitivity check without altering Base forecasts.
""",
        encoding="utf-8",
    )

    print(f"Adidas (ADS.DE) full Phases 1-4 pipeline complete -> {ads_dir}")
    print(f"  EUR WACC: {wacc_res['wacc']:.2%} | Base Gordon DCF: EUR {dcf_gordon['value_per_share']:.2f}/sh vs Market EUR {ref_price:.2f}")


if __name__ == "__main__":
    main()
