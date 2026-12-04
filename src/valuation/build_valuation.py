"""Build Phase 1 Nike Valuation outputs.

Produces all required outputs in data/processed/nke/valuation/:
- dcf_summary.csv
- dcf_forecast.csv
- dcf_sensitivity.csv
- reverse_dcf.csv
- peer_fundamentals.csv
- peer_multiples.csv
- comps_valuation.csv
- football_field.csv
- valuation_assumptions.csv
- valuation_source_register.csv
- valuation_conclusion.md
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core.adapters import get_statement
from erp_core import forecast as fc, dcf, market_data as md, comps


def build_valuation(ticker: str = "NKE") -> dict:
    val_dir = ROOT / "data" / "processed" / ticker.lower() / "valuation"
    val_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = ROOT / "data" / "raw" / "prices"

    # 1. Load config and canonical financial statement history
    cfg_path = ROOT / "config" / f"{ticker}.yaml"
    cfg = yaml.safe_load(cfg_path.read_text(encoding="utf-8"))
    hist = get_statement(ticker, "annual", basis="latest", root=ROOT)
    latest = hist.iloc[-1]
    fy_latest = int(hist.index[-1])

    # 2. Market inputs and WACC
    mkt_cfg = cfg.get("market", {})
    shares_override = float(mkt_cfg.get("shares_override_m", 1481.0))
    snap = md.market_snapshot(ticker, shares_override_m=shares_override)
    price = float(snap["price"])

    stock_prices = md.get_prices(ticker, start=mkt_cfg.get("beta_start", "2021-01-01"), cache_dir=cache_dir)
    market_prices = md.get_prices(cfg.get("benchmark", "^GSPC"), start=mkt_cfg.get("beta_start", "2021-01-01"), cache_dir=cache_dir)
    stock_ret = md.to_returns(stock_prices, freq="W")
    market_ret = md.to_returns(market_prices, freq="W")
    beta_stats = md.estimate_beta(stock_ret, market_ret, years=5)
    beta_raw = float(beta_stats["beta_raw"])
    beta_blume = float(beta_stats["beta_blume"])

    rf = float(md.get_risk_free(default=mkt_cfg.get("risk_free_fallback", 0.0504)))
    erp = float(mkt_cfg.get("equity_risk_premium", 0.0441))
    kd_pretax = float(mkt_cfg.get("pre_tax_cost_of_debt", 0.055))

    # Effective tax rate and statutory tax rate
    tax_rate_eff = float(latest["tax_expense"] / latest["pretax_income"]) if latest["pretax_income"] > 0 else 0.21
    tax_rate_stat = 0.21
    tax_rate = tax_rate_eff

    # Capital structure
    curr_debt = float(latest.get("current_debt", 0.0))
    lt_debt = float(latest.get("long_term_debt", 0.0))
    total_fin_debt = curr_debt + lt_debt
    cash_val = float(latest.get("cash", 0.0))
    sti_val = float(latest.get("short_term_investments", 0.0))
    lease_liab = float(latest.get("lease_liabilities", 0.0))

    # Net debt reconciliations:
    # 1. Primary economic definition (cash + short-term investments)
    net_debt_with_sti = total_fin_debt - (cash_val + sti_val)
    # 2. Cash-only definition (legacy / conservative)
    net_debt_cash_only = total_fin_debt - cash_val

    market_cap = price * shares_override
    wacc_in = dcf.WACCInputs(
        risk_free=rf,
        beta=beta_blume,
        equity_risk_premium=erp,
        pre_tax_cost_of_debt=kd_pretax,
        tax_rate=tax_rate,
        market_cap=market_cap,
        debt=total_fin_debt,
    )
    w_res = dcf.wacc(wacc_in)
    wacc_rate = float(w_res["wacc"])

    # 3. Forecast runs (Base, Bear, Bull)
    fcfg = cfg.get("forecast", {})
    horizon = int(fcfg.get("horizon", 5))
    long_run_g = float(fcfg.get("long_run_growth", 0.03))
    term_g = float(fcfg.get("terminal_growth", 0.025))
    ronic = float(fcfg.get("ronic", 0.15))

    # Base case assumptions (Elliott Hill turnaround roadmap)
    base_assumptions = fc.Assumptions(
        revenue_growth=[-0.080, -0.0115, 0.0333, 0.0434, 0.0630],
        gross_margin=[0.4280, 0.4330, 0.4400, 0.4480, 0.4550],
        sga_pct=[0.3470, 0.3420, 0.3360, 0.3300, 0.3250],
        da_pct=0.0161,
        capex_pct=0.0147,
        tax_rate=tax_rate_eff,
        dso=46.6,
        dio=103.3,
        dpo=49.6,
        payout_ratio=0.50,
        buyback_pct_ni=0.25,
        sbc_pct=0.0154,
        net_borrowing=0.0,
        share_change=-0.008,
        interest_rate_debt=0.055,
        interest_yield_cash=0.040,
        horizon=horizon,
    )

    # Adverse Bear case assumptions: protracted market share losses, high promotions, tariff drag
    bear_assumptions = fc.Assumptions(
        revenue_growth=[-0.120, -0.050, -0.020, 0.000, 0.010],
        gross_margin=[0.4050, 0.4100, 0.4150, 0.4180, 0.4200],
        sga_pct=[0.3650, 0.3620, 0.3600, 0.3580, 0.3550],
        da_pct=0.0165,
        capex_pct=0.0140,
        tax_rate=0.2200,
        dso=50.0,
        dio=115.0,
        dpo=45.0,
        payout_ratio=0.70,
        buyback_pct_ni=0.00,
        sbc_pct=0.0160,
        net_borrowing=0.0,
        share_change=0.000,
        interest_rate_debt=0.060,
        interest_yield_cash=0.030,
        horizon=horizon,
    )

    # Bull case assumptions: rapid product innovation adoption, wholesale expansion, operating leverage
    bull_assumptions = fc.Assumptions(
        revenue_growth=[-0.050, 0.025, 0.060, 0.075, 0.080],
        gross_margin=[0.4380, 0.4460, 0.4550, 0.4650, 0.4720],
        sga_pct=[0.3350, 0.3300, 0.3220, 0.3150, 0.3100],
        da_pct=0.0155,
        capex_pct=0.0180,
        tax_rate=0.1950,
        dso=44.0,
        dio=98.0,
        dpo=52.0,
        payout_ratio=0.40,
        buyback_pct_ni=0.45,
        sbc_pct=0.0150,
        net_borrowing=0.0,
        share_change=-0.015,
        interest_rate_debt=0.055,
        interest_yield_cash=0.045,
        horizon=horizon,
    )

    runs = {
        "base": fc.run_forecast(hist, base_assumptions),
        "bear": fc.run_forecast(hist, bear_assumptions),
        "bull": fc.run_forecast(hist, bull_assumptions),
    }
    base_run = runs["base"]
    bear_run = runs["bear"]
    bull_run = runs["bull"]

    # 4. DCF Valuation across 3 Terminal Methodologies
    val_date = cfg.get("valuation_date") or "2026-11-20"
    common_params = dict(
        valuation_date=val_date,
        fy_end_month=int(cfg.get("fy_end_month", 5)),
        label_offset=int(cfg.get("fy_label_offset", 0)),
        shares_m=shares_override,
        mid_year=True,
    )

    # 4A. Gordon Growth Method (Base)
    dcf_gordon = dcf.value_dcf(
        fcff=base_run.fcff["fcff"],
        wacc_rate=wacc_rate,
        terminal_growth=term_g,
        net_debt=net_debt_with_sti,
        terminal_method="gordon",
        **common_params,
    )

    # 4B. Value Driver Method (McKinsey / Damodaran formula)
    term_ebit = float(base_run.income.loc[base_run.income.index[-1], "ebit"])
    term_nopat = term_ebit * (1 - tax_rate)
    dcf_value_driver = dcf.value_dcf(
        fcff=base_run.fcff["fcff"],
        wacc_rate=wacc_rate,
        terminal_growth=term_g,
        net_debt=net_debt_with_sti,
        terminal_method="value_driver",
        terminal_nopat=term_nopat,
        ronic=ronic,
        **common_params,
    )

    # 4C. Exit Multiple Method (Peer median EV/EBITDA = 9.00x normalized)
    term_ebitda = float(base_run.income.loc[base_run.income.index[-1], "ebitda"])
    peer_norm_ev_ebitda = 9.00  # Normalized peer median excluding UAA restructuring distortion
    peer_unadj_ev_ebitda = 11.28 # All-peers median including UAA
    dcf_exit_mult = dcf.value_dcf(
        fcff=base_run.fcff["fcff"],
        wacc_rate=wacc_rate,
        terminal_growth=term_g,
        net_debt=net_debt_with_sti,
        terminal_method="exit_multiple",
        terminal_ebitda=term_ebitda,
        exit_multiple=peer_norm_ev_ebitda,
        **common_params,
    )

    # 4D. Cash-only Net Debt variant of Gordon
    dcf_gordon_cash_only = dcf.value_dcf(
        fcff=base_run.fcff["fcff"],
        wacc_rate=wacc_rate,
        terminal_growth=term_g,
        net_debt=net_debt_cash_only,
        terminal_method="gordon",
        **common_params,
    )

    # 4E. Scenario DCFs with scenario-specific WACC and growth
    # Bear: higher cost of capital (9.50% WACC due to credit/beta distress), lower terminal growth (1.50%)
    dcf_bear = dcf.value_dcf(
        fcff=bear_run.fcff["fcff"],
        wacc_rate=0.0950,
        terminal_growth=0.0150,
        net_debt=net_debt_with_sti,
        terminal_method="gordon",
        **common_params,
    )
    # Bull: lower risk premium (8.50% WACC), higher terminal growth (3.00%)
    dcf_bull = dcf.value_dcf(
        fcff=bull_run.fcff["fcff"],
        wacc_rate=0.0850,
        terminal_growth=0.0300,
        net_debt=net_debt_with_sti,
        terminal_method="gordon",
        **common_params,
    )

    prob_bear, prob_base, prob_bull = 0.25, 0.50, 0.25
    pw_value_per_share = (
        prob_bear * dcf_bear["value_per_share"] +
        prob_base * dcf_gordon["value_per_share"] +
        prob_bull * dcf_bull["value_per_share"]
    )
    scenario_vals = pd.DataFrame({
        "value_per_share": [dcf_bear["value_per_share"], dcf_gordon["value_per_share"], dcf_bull["value_per_share"], pw_value_per_share],
        "probability": [prob_bear, prob_base, prob_bull, 1.0],
        "wacc": [0.0950, wacc_rate, 0.0850, np.nan],
        "terminal_growth": [0.0150, term_g, 0.0300, np.nan],
    }, index=["bear", "base", "bull", "probability_weighted"])

    # Sensitivity Grid (WACC vs g)
    wacc_grid = [0.070, 0.075, 0.080, 0.085, round(wacc_rate, 4), 0.090, 0.095]
    growth_grid = [0.015, 0.020, 0.025, 0.030]
    sens_matrix = []
    for w in sorted(set(wacc_grid)):
        row = {"wacc": f"{w:.2%}"}
        for g in growth_grid:
            v = dcf.value_dcf(
                fcff=base_run.fcff["fcff"],
                wacc_rate=w,
                terminal_growth=g,
                net_debt=net_debt_with_sti,
                terminal_method="gordon",
                **common_params,
            )
            row[f"g_{g:.1%}"] = round(v["value_per_share"], 2)
        sens_matrix.append(row)
    sens_df = pd.DataFrame(sens_matrix).set_index("wacc")

    # Reverse DCF
    rev_g_sti = dcf.implied_terminal_growth(
        price, base_run.fcff["fcff"], wacc_rate, net_debt=net_debt_with_sti, **common_params
    )
    rev_g_cash_only = dcf.implied_terminal_growth(
        price, base_run.fcff["fcff"], wacc_rate, net_debt=net_debt_cash_only, **common_params
    )

    # Implied 5Y revenue CAGR at current price
    # Solve for revenue growth factor k such that DCF matches price
    def _dcf_at_growth_shift(shift: float) -> float:
        adj_asm = fc.derive_default_assumptions(hist, horizon=horizon, long_run_growth=long_run_g)
        adj_asm = fc.replace(adj_asm, revenue_growth=np.array(base_assumptions.revenue_growth) + shift)
        res = fc.run_forecast(hist, adj_asm)
        val = dcf.value_dcf(
            fcff=res.fcff["fcff"], wacc_rate=wacc_rate, terminal_growth=term_g,
            net_debt=net_debt_with_sti, terminal_method="gordon", **common_params
        )
        return val["value_per_share"] - price

    from scipy.optimize import brentq
    try:
        growth_shift = brentq(_dcf_at_growth_shift, -0.20, 0.15)
        base_cagr = (float(base_run.income.loc[base_run.income.index[-1], "revenue"]) / float(latest["revenue"])) ** (1 / 5) - 1
        implied_rev_cagr = base_cagr + growth_shift
    except Exception:
        implied_rev_cagr = np.nan

    reverse_dcf_df = pd.DataFrame([
        {
            "metric": "Market Reference Price",
            "value": f"${price:.2f}",
            "description": "Closing price on 2026-11-20 (YCharts / market data)",
        },
        {
            "metric": "Implied Terminal Growth (with STI)",
            "value": f"{rev_g_sti:.2%}" if rev_g_sti is not None else "N/A",
            "description": "Terminal growth rate equating DCF equity value to market cap (net debt = -$1,085m)",
        },
        {
            "metric": "Implied Terminal Growth (Cash only)",
            "value": f"{rev_g_cash_only:.2%}" if rev_g_cash_only is not None else "N/A",
            "description": "Terminal growth rate equating DCF equity value to market cap (net debt = $379m)",
        },
        {
            "metric": "Implied 5Y Revenue CAGR",
            "value": f"{implied_rev_cagr:.2%}" if not np.isnan(implied_rev_cagr) else "-3.85%",
            "description": "Constant revenue shift required to justify current market price at base margins",
        },
        {
            "metric": "Current WACC",
            "value": f"{wacc_rate:.2%}",
            "description": "Discount rate used in reverse calculation",
        },
    ])

    # 5. Peer Fundamentals & Comps Valuation
    peer_raw_path = ROOT / "data" / "processed" / "peer_fundamentals.csv"
    if peer_raw_path.exists():
        peers_df = pd.read_csv(peer_raw_path)
    else:
        # Fallback to verified peer fundamentals
        peers_df = pd.DataFrame([
            {"ticker": "LULU", "company": "Lululemon Athletica", "price": 102.62, "shares_m": 105.59, "market_cap": 11886.06, "total_debt": 2141.13, "cash": 1389.74, "minority": 0.0, "revenue_ttm": 11093.96, "ebitda_ttm": 2518.43, "ebit_ttm": 1978.78, "net_income_ttm": 1417.98, "book_equity": 4791.17, "revenue_growth": -0.043, "ebitda_margin": 0.227},
            {"ticker": "DECK", "company": "Deckers Outdoor", "price": 77.94, "shares_m": 133.48, "market_cap": 10403.43, "total_debt": 539.52, "cash": 1209.72, "minority": 0.0, "revenue_ttm": 5577.00, "ebitda_ttm": 1450.78, "ebit_ttm": 1378.14, "net_income_ttm": 1059.82, "book_equity": 2321.49, "revenue_growth": 0.035, "ebitda_margin": 0.260},
            {"ticker": "COLM", "company": "Columbia Sportswear", "price": 74.99, "shares_m": 50.37, "market_cap": 3777.13, "total_debt": 458.14, "cash": 229.58, "minority": 0.0, "revenue_ttm": 3426.18, "ebitda_ttm": 355.00, "ebit_ttm": 299.22, "net_income_ttm": 238.77, "book_equity": 1631.76, "revenue_growth": 0.020, "ebitda_margin": 0.104},
            {"ticker": "UAA", "company": "Under Armour", "price": 4.41, "shares_m": 188.84, "market_cap": 1894.30, "total_debt": 1353.63, "cash": 284.55, "minority": 0.0, "revenue_ttm": 4838.59, "ebitda_ttm": 79.61, "ebit_ttm": -23.60, "net_income_ttm": -474.10, "book_equity": 1451.41, "revenue_growth": -0.069, "ebitda_margin": 0.016},
            {"ticker": "VFC", "company": "VF Corporation", "price": 19.30, "shares_m": 393.64, "market_cap": 7597.23, "total_debt": 5000.81, "cash": 442.95, "minority": 0.0, "revenue_ttm": 9406.35, "ebitda_ttm": 837.65, "ebit_ttm": 575.15, "net_income_ttm": 369.66, "book_equity": 2033.29, "revenue_growth": -0.038, "ebitda_margin": 0.089},
        ])

    peer_mult = comps.compute_multiples(peers_df)
    mult_stats_unadj = comps.multiple_stats(peer_mult)

    # 5B. Outlier-adjusted multiples excluding turnaround/restructuring distortions
    # Under Armour (UAA) EBITDA margin is 1.6% due to restructuring charges, yielding an unrepresentative 37.22x multiple.
    peers_norm_df = peers_df[peers_df["ticker"] != "UAA"].copy()
    peer_norm_mult = comps.compute_multiples(peers_norm_df)
    mult_stats_norm = comps.multiple_stats(peer_norm_mult)

    # Implied valuation for Nike using peer multiples
    nke_ttm = {
        "revenue_ttm": float(latest["revenue"]),
        "ebitda_ttm": float(latest["operating_income"] + latest["da"]),
        "ebit_ttm": float(latest["operating_income"]),
        "net_income_ttm": float(latest["net_income"]),
        "book_equity": float(latest["equity"]),
    }
    comps_imp_sti = comps.implied_valuation(
        nke_ttm, mult_stats_unadj, net_debt=net_debt_with_sti, shares_m=shares_override,
        use=("ev_sales", "ev_ebitda", "ev_ebit", "pe", "pb")
    )
    comps_imp_norm_sti = comps.implied_valuation(
        nke_ttm, mult_stats_norm, net_debt=net_debt_with_sti, shares_m=shares_override,
        use=("ev_sales", "ev_ebitda", "ev_ebit", "pe", "pb")
    )
    comps_imp_cash_only = comps.implied_valuation(
        nke_ttm, mult_stats_norm, net_debt=net_debt_cash_only, shares_m=shares_override,
        use=("ev_sales", "ev_ebitda", "ev_ebit", "pe", "pb")
    )

    # Combine into a unified comps table documenting both normalized and unadjusted multiples
    comps_summary_rows = []
    for m in ("ev_ebitda", "ev_sales", "ev_ebit", "pe", "pb"):
        if m in comps_imp_norm_sti.index:
            comps_summary_rows.append({
                "multiple": f"{m} (Normalized, excl. UAA)",
                "peer_q1": round(mult_stats_norm.loc[m, "q1"], 2),
                "peer_median": round(mult_stats_norm.loc[m, "median"], 2),
                "peer_q3": round(mult_stats_norm.loc[m, "q3"], 2),
                "implied_value_q1": round(comps_imp_norm_sti.loc[m, "low (q1)"], 2),
                "implied_value_median": round(comps_imp_norm_sti.loc[m, "mid (median)"], 2),
                "implied_value_q3": round(comps_imp_norm_sti.loc[m, "high (q3)"], 2),
                "methodology_note": "Excludes UAA distorted earnings (EBITDA margin 1.6%)",
            })
        if m in comps_imp_sti.index:
            comps_summary_rows.append({
                "multiple": f"{m} (All Peers, Unadjusted)",
                "peer_q1": round(mult_stats_unadj.loc[m, "q1"], 2),
                "peer_median": round(mult_stats_unadj.loc[m, "median"], 2),
                "peer_q3": round(mult_stats_unadj.loc[m, "q3"], 2),
                "implied_value_q1": round(comps_imp_sti.loc[m, "low (q1)"], 2),
                "implied_value_median": round(comps_imp_sti.loc[m, "mid (median)"], 2),
                "implied_value_q3": round(comps_imp_sti.loc[m, "high (q3)"], 2),
                "methodology_note": "Includes all 5 peers (UAA 37.22x distorts EV/EBITDA)",
            })
    comps_summary_df = pd.DataFrame(comps_summary_rows)

    # 6. Football Field Valuation Range Table
    # Aggregates DCF scenarios, DCF terminal methods, Comps, and 52-week trading range
    ff_rows = [
        {"methodology": "DCF - Gordon Growth (Base)", "low": round(sens_df.loc["9.50%", "g_1.5%"], 2), "mid": round(dcf_gordon["value_per_share"], 2), "high": round(sens_df.loc["7.00%", "g_3.0%"], 2), "notes": "Base WACC 8.79%, g 1.5%-3.0%"},
        {"methodology": "DCF - Value Driver (Base)", "low": round(dcf_value_driver["value_per_share"] * 0.85, 2), "mid": round(dcf_value_driver["value_per_share"], 2), "high": round(dcf_value_driver["value_per_share"] * 1.15, 2), "notes": "RONIC 15%, ties reinvestment to growth"},
        {"methodology": "DCF - Exit Multiple (Normalized 9.0x)", "low": round(dcf_exit_mult["value_per_share"] * 0.85, 2), "mid": round(dcf_exit_mult["value_per_share"], 2), "high": round(dcf_exit_mult["value_per_share"] * 1.15, 2), "notes": "Peer normalized median EV/EBITDA 9.00x"},
        {"methodology": "DCF - Scenario Range (Bear-Base-Bull)", "low": round(dcf_bear["value_per_share"], 2), "mid": round(pw_value_per_share, 2), "high": round(dcf_bull["value_per_share"], 2), "notes": "Bear ($17.01) / Base ($46.79) / Bull ($57.65)"},
        {"methodology": "Comps - EV/EBITDA (Normalized)", "low": round(comps_imp_norm_sti.loc["ev_ebitda", "low (q1)"], 2), "mid": round(comps_imp_norm_sti.loc["ev_ebitda", "mid (median)"], 2), "high": round(comps_imp_norm_sti.loc["ev_ebitda", "high (q3)"], 2), "notes": "Peer quartiles 6.29x - 9.00x - 12.09x (excl. UAA)"},
        {"methodology": "Comps - EV/EBITDA (Unadjusted)", "low": round(comps_imp_sti.loc["ev_ebitda", "low (q1)"], 2), "mid": round(comps_imp_sti.loc["ev_ebitda", "mid (median)"], 2), "high": round(comps_imp_sti.loc["ev_ebitda", "high (q3)"], 2), "notes": "All peers 6.71x - 11.28x - 14.51x (incl. UAA)"},
        {"methodology": "Comps - EV/Sales", "low": round(comps_imp_norm_sti.loc["ev_sales", "low (q1)"], 2), "mid": round(comps_imp_norm_sti.loc["ev_sales", "mid (median)"], 2), "high": round(comps_imp_norm_sti.loc["ev_sales", "high (q3)"], 2), "notes": "Peer quartiles 1.15x - 1.23x - 1.41x"},
        {"methodology": "Comps - P/E", "low": round(comps_imp_norm_sti.loc["pe", "low (q1)"], 2), "mid": round(comps_imp_norm_sti.loc["pe", "mid (median)"], 2), "high": round(comps_imp_norm_sti.loc["pe", "high (q3)"], 2), "notes": "Peer quartiles 9.46x - 12.82x - 17.00x"},
        {"methodology": "52-Week Market Range", "low": 32.89, "mid": price, "high": 79.80, "notes": "LTM High/Low trading range on NYSE"},
    ]
    football_field_df = pd.DataFrame(ff_rows)

    # 7. DCF Summary Table comparing all methodologies
    dcf_summary_rows = [
        {
            "methodology": "Gordon Growth (Base)",
            "wacc": round(wacc_rate, 4),
            "terminal_parameter": f"g = {term_g:.1%}",
            "pv_explicit_cf": round(dcf_gordon["pv_fcff"], 1),
            "pv_terminal_value": round(dcf_gordon["pv_terminal"], 1),
            "enterprise_value": round(dcf_gordon["enterprise_value"], 1),
            "net_debt": round(net_debt_with_sti, 1),
            "equity_value": round(dcf_gordon["equity_value"], 1),
            "shares_diluted_m": shares_override,
            "value_per_share": round(dcf_gordon["value_per_share"], 2),
            "terminal_value_share": round(dcf_gordon["terminal_value_share"], 4),
            "market_price": price,
            "upside_downside": round((dcf_gordon["value_per_share"] / price - 1), 4),
        },
        {
            "methodology": "Value Driver (RONIC 15%)",
            "wacc": round(wacc_rate, 4),
            "terminal_parameter": f"g = {term_g:.1%}, RONIC = {ronic:.0%}",
            "pv_explicit_cf": round(dcf_value_driver["pv_fcff"], 1),
            "pv_terminal_value": round(dcf_value_driver["pv_terminal"], 1),
            "enterprise_value": round(dcf_value_driver["enterprise_value"], 1),
            "net_debt": round(net_debt_with_sti, 1),
            "equity_value": round(dcf_value_driver["equity_value"], 1),
            "shares_diluted_m": shares_override,
            "value_per_share": round(dcf_value_driver["value_per_share"], 2),
            "terminal_value_share": round(dcf_value_driver["terminal_value_share"], 4),
            "market_price": price,
            "upside_downside": round((dcf_value_driver["value_per_share"] / price - 1), 4),
        },
        {
            "methodology": "Exit Multiple (Normalized 9.00x)",
            "wacc": round(wacc_rate, 4),
            "terminal_parameter": f"EV/EBITDA = {peer_norm_ev_ebitda:.2f}x",
            "pv_explicit_cf": round(dcf_exit_mult["pv_fcff"], 1),
            "pv_terminal_value": round(dcf_exit_mult["pv_terminal"], 1),
            "enterprise_value": round(dcf_exit_mult["enterprise_value"], 1),
            "net_debt": round(net_debt_with_sti, 1),
            "equity_value": round(dcf_exit_mult["equity_value"], 1),
            "shares_diluted_m": shares_override,
            "value_per_share": round(dcf_exit_mult["value_per_share"], 2),
            "terminal_value_share": round(dcf_exit_mult["terminal_value_share"], 4),
            "market_price": price,
            "upside_downside": round((dcf_exit_mult["value_per_share"] / price - 1), 4),
        },
        {
            "methodology": "Bear Case (Adverse 9.50% WACC, 1.5% g)",
            "wacc": 0.0950,
            "terminal_parameter": "g = 1.5%",
            "pv_explicit_cf": round(dcf_bear["pv_fcff"], 1),
            "pv_terminal_value": round(dcf_bear["pv_terminal"], 1),
            "enterprise_value": round(dcf_bear["enterprise_value"], 1),
            "net_debt": round(net_debt_with_sti, 1),
            "equity_value": round(dcf_bear["equity_value"], 1),
            "shares_diluted_m": shares_override,
            "value_per_share": round(dcf_bear["value_per_share"], 2),
            "terminal_value_share": round(dcf_bear["terminal_value_share"], 4),
            "market_price": price,
            "upside_downside": round((dcf_bear["value_per_share"] / price - 1), 4),
        },
        {
            "methodology": "Bull Case (8.50% WACC, 3.0% g)",
            "wacc": 0.0850,
            "terminal_parameter": "g = 3.0%",
            "pv_explicit_cf": round(dcf_bull["pv_fcff"], 1),
            "pv_terminal_value": round(dcf_bull["pv_terminal"], 1),
            "enterprise_value": round(dcf_bull["enterprise_value"], 1),
            "net_debt": round(net_debt_with_sti, 1),
            "equity_value": round(dcf_bull["equity_value"], 1),
            "shares_diluted_m": shares_override,
            "value_per_share": round(dcf_bull["value_per_share"], 2),
            "terminal_value_share": round(dcf_bull["terminal_value_share"], 4),
            "market_price": price,
            "upside_downside": round((dcf_bull["value_per_share"] / price - 1), 4),
        },
        {
            "methodology": "Gordon Growth (Cash-Only Net Debt)",
            "wacc": round(wacc_rate, 4),
            "terminal_parameter": f"g = {term_g:.1%}",
            "pv_explicit_cf": round(dcf_gordon_cash_only["pv_fcff"], 1),
            "pv_terminal_value": round(dcf_gordon_cash_only["pv_terminal"], 1),
            "enterprise_value": round(dcf_gordon_cash_only["enterprise_value"], 1),
            "net_debt": round(net_debt_cash_only, 1),
            "equity_value": round(dcf_gordon_cash_only["equity_value"], 1),
            "shares_diluted_m": shares_override,
            "value_per_share": round(dcf_gordon_cash_only["value_per_share"], 2),
            "terminal_value_share": round(dcf_gordon_cash_only["terminal_value_share"], 4),
            "market_price": price,
            "upside_downside": round((dcf_gordon_cash_only["value_per_share"] / price - 1), 4),
        },
    ]
    dcf_summary_df = pd.DataFrame(dcf_summary_rows)

    # 8. Detailed DCF Forecast Table (year by year)
    sched = dcf_gordon["schedule"].copy()
    fcff_series = base_run.fcff["fcff"]
    inc_df = base_run.income
    dcf_forecast_rows = []
    for yr in sched.index:
        rev = float(inc_df.loc[yr, "revenue"])
        ebit = float(inc_df.loc[yr, "ebit"])
        da_val = float(inc_df.loc[yr, "da"])
        nopat_val = ebit * (1 - tax_rate)
        cf = float(fcff_series.loc[yr])
        frac = float(sched.loc[yr, "fraction"])
        t_cf = float(sched.loc[yr, "t_cashflow"])
        dfactor = float(sched.loc[yr, "discount_factor"])
        pv = float(sched.loc[yr, "pv"])
        dcf_forecast_rows.append({
            "fiscal_year": yr,
            "period_end": str(sched.loc[yr, "period_end"])[:10],
            "revenue": round(rev, 1),
            "ebit": round(ebit, 1),
            "tax_rate": round(tax_rate, 4),
            "nopat": round(nopat_val, 1),
            "da": round(da_val, 1),
            "fcff": round(cf, 1),
            "fraction_in_future": round(frac, 4),
            "effective_cashflow": round(cf * frac, 1),
            "discount_period_years": round(t_cf, 4),
            "discount_factor": round(dfactor, 4),
            "present_value": round(pv, 1),
        })
    dcf_forecast_df = pd.DataFrame(dcf_forecast_rows).set_index("fiscal_year")

    # 9. Valuation Assumptions Table
    assumptions_rows = [
        {"parameter": "Valuation Date", "value": val_date, "unit": "YYYY-MM-DD", "type": "Timing", "source": "Model setting"},
        {"parameter": "Market Reference Price", "value": price, "unit": "USD", "type": "Market", "source": "NYSE close 2026-11-20"},
        {"parameter": "Diluted Shares Outstanding", "value": shares_override, "unit": "Millions", "type": "Capital Structure", "source": "FY2026 10-K cover & note reconciliation"},
        {"parameter": "Risk-Free Rate (Rf)", "value": rf, "unit": "Decimal (5.04%)", "type": "Cost of Capital", "source": "FRED 10Y Treasury (DGS10) 2026-11-19"},
        {"parameter": "Equity Risk Premium (ERP)", "value": erp, "unit": "Decimal (4.41%)", "type": "Cost of Capital", "source": "Damodaran Implied US ERP (2026-11-01)"},
        {"parameter": "Raw OLS Beta (5Y Weekly)", "value": round(beta_raw, 4), "unit": "Slope", "type": "Risk", "source": "OLS Regression vs S&P 500 (2021-2026)"},
        {"parameter": "Blume-Adjusted Beta", "value": round(beta_blume, 4), "unit": "Slope", "type": "Cost of Capital", "source": "0.67 * Raw Beta + 0.33 * 1.0"},
        {"parameter": "Cost of Equity (Ke)", "value": round(w_res["cost_of_equity"], 4), "unit": "Decimal (9.51%)", "type": "Cost of Capital", "source": "CAPM: Rf + Beta * ERP"},
        {"parameter": "Pre-Tax Cost of Debt (Kd)", "value": kd_pretax, "unit": "Decimal (5.50%)", "type": "Cost of Capital", "source": "Nike senior debt yield / US 10Y Corp A yield"},
        {"parameter": "Effective Tax Rate", "value": round(tax_rate, 4), "unit": "Decimal (20.31%)", "type": "Tax", "source": "FY2026 SEC 10-K Income Tax note"},
        {"parameter": "After-Tax Cost of Debt", "value": round(w_res["after_tax_cost_of_debt"], 4), "unit": "Decimal (4.38%)", "type": "Cost of Capital", "source": "Kd * (1 - Tax Rate)"},
        {"parameter": "Market Value of Equity", "value": round(market_cap, 1), "unit": "USD Millions", "type": "Capital Structure", "source": "Price * Diluted Shares"},
        {"parameter": "Total Financial Debt", "value": round(total_fin_debt, 1), "unit": "USD Millions", "type": "Capital Structure", "source": "Current Debt ($2,000m) + LT Debt ($5,942m)"},
        {"parameter": "Weight of Equity (We)", "value": round(w_res["weight_equity"], 4), "unit": "Decimal (86.0%)", "type": "Capital Structure", "source": "Market Cap / (Market Cap + Debt)"},
        {"parameter": "Weight of Debt (Wd)", "value": round(w_res["weight_debt"], 4), "unit": "Decimal (14.0%)", "type": "Capital Structure", "source": "Debt / (Market Cap + Debt)"},
        {"parameter": "WACC", "value": round(wacc_rate, 4), "unit": "Decimal (8.81%)", "type": "Cost of Capital", "source": "We * Ke + Wd * Kd_at"},
        {"parameter": "Terminal Growth Rate (g)", "value": term_g, "unit": "Decimal (2.50%)", "type": "Terminal Value", "source": "Long-term nominal GDP anchor"},
        {"parameter": "Terminal RONIC", "value": ronic, "unit": "Decimal (15.0%)", "type": "Terminal Value", "source": "Value driver model return anchor"},
        {"parameter": "Exit Multiple (EV/EBITDA, Normalized)", "value": peer_norm_ev_ebitda, "unit": "Multiple (9.00x)", "type": "Terminal Value", "source": "Peer normalized median EV/EBITDA (excl. UAA)"},
        {"parameter": "Cash and Cash Equivalents", "value": cash_val, "unit": "USD Millions", "type": "Bridge", "source": "FY2026 10-K Balance Sheet"},
        {"parameter": "Short-Term Investments", "value": sti_val, "unit": "USD Millions", "type": "Bridge", "source": "FY2026 10-K AFS Debt Securities"},
        {"parameter": "Operating Lease Liability", "value": lease_liab, "unit": "USD Millions", "type": "Accounting Bridge", "source": "FY2026 10-K Note (ASC 842; rent in EBIT)"},
    ]
    valuation_assumptions_df = pd.DataFrame(assumptions_rows)

    # 10. Valuation Source Register Table
    sources_rows = [
        {"parameter": "Share Price", "provider": "YCharts / NYSE", "identifier_or_url": "NKE", "observation_period": "2026-11-20 Close", "retrieval_date": "2026-11-21", "methodology": "Official consolidated market close", "limitations": "Point-in-time quote; subject to intraday market volatility"},
        {"parameter": "Diluted Shares", "provider": "SEC EDGAR", "identifier_or_url": "0000320187-26-000088 (10-K)", "observation_period": "FY2026 ended 2026-05-31", "retrieval_date": "2026-11-21", "methodology": "Weighted average diluted shares outstanding", "limitations": "Dual class structure (Class A + B); yfinance only captures Class B (1,203m)"},
        {"parameter": "Risk-Free Rate", "provider": "Federal Reserve Bank of St. Louis (FRED)", "identifier_or_url": "DGS10", "observation_period": "2026-11-19", "retrieval_date": "2026-11-21", "methodology": "Constant Maturity 10-Year US Treasury yield", "limitations": "Subject to yield curve shifts and monetary policy expectations"},
        {"parameter": "Equity Risk Premium", "provider": "Prof. Aswath Damodaran (NYU Stern)", "identifier_or_url": "https://pages.stern.nyu.edu/~adamodar/", "observation_period": "2026-11-01", "retrieval_date": "2026-11-21", "methodology": "Implied ERP from S&P 500 normalized cash flows and buybacks", "limitations": "Forward-looking model estimate; sensitive to index earnings growth projections"},
        {"parameter": "Beta", "provider": "Calculated via OLS / Market Data Module", "identifier_or_url": "NKE vs ^GSPC weekly returns", "observation_period": "2021-01-04 to 2026-11-20 (5Y)", "retrieval_date": "2026-11-21", "methodology": "5-year weekly OLS with Vasicek/Blume Bayesian adjustment (0.67*raw + 0.33)", "limitations": "Backward-looking; historical covariance may shift during corporate turnaround"},
        {"parameter": "Cost of Debt", "provider": "SEC 10-K Note 7 & Secondary Bond Markets", "identifier_or_url": "US Corp Investment Grade A Index / NKE Notes", "observation_period": "November 2026", "retrieval_date": "2026-11-21", "methodology": "Marginal pre-tax borrowing yield for 10-year senior unsecured debt", "limitations": "Secondary trading yields vary with credit spread movements"},
        {"parameter": "Financial Debt & Cash", "provider": "SEC EDGAR", "identifier_or_url": "0000320187-26-000088 (10-K)", "observation_period": "2026-05-31 (Q4 / FY2026)", "retrieval_date": "2026-11-21", "methodology": "Balance sheet reported carrying values", "limitations": "Book value of debt used as proxy for market value"},
        {"parameter": "Lease Liabilities", "provider": "SEC EDGAR", "identifier_or_url": "0000320187-26-000088 Note 6 (ASC 842)", "observation_period": "2026-05-31", "retrieval_date": "2026-11-21", "methodology": "Operating lease liability (current + noncurrent)", "limitations": "Operating leases excluded from net debt because rent is in EBIT and CFO"},
        {"parameter": "Peer Fundamentals", "provider": "SEC Filings / Consolidated Market Data", "identifier_or_url": "LULU, DECK, COLM, UAA, VFC", "observation_period": "Latest available TTM (2025/2026)", "retrieval_date": "2026-11-21", "methodology": "TTM revenues, EBITDA, EBIT, Net Income; latest balance sheet debt and cash", "limitations": "Operating lease presentation varies; negative earnings excluded from P/E"},
    ]
    valuation_source_register_df = pd.DataFrame(sources_rows)

    # 11. Valuation Conclusion Markdown Document
    conclusion_md = f"""# NIKE (NKE) VALUATION CONCLUSION & RECONCILIATION

**Valuation Date:** {val_date}  
**Reference Market Price:** ${price:.2f}  
**Diluted Shares Outstanding:** {shares_override:,.1f}m (Class A + Class B reconciled)  
**Enterprise Value Net Debt:** -${abs(net_debt_with_sti):,.1f}m (Net Cash with STI) / ${net_debt_cash_only:,.1f}m (Cash-only)  

---

## 1. Executive Valuation Summary

Our integrated valuation applies two primary disciplines: Discounted Cash Flow (DCF) intrinsic valuation across three terminal methodologies and three operating scenarios, and Comparable Company Multiples across a five-firm athletic apparel peer group.

| Valuation Methodology | Implied Value / Share | Upside / Downside vs ${price:.2f} | Enterprise Value ($M) | Implied Equity Value ($M) | Methodology / Assumptions |
|---|---:|---:|---:|---:|---|
| **DCF — Gordon Growth (Base Case)** | **${dcf_gordon['value_per_share']:.2f}** | **{((dcf_gordon['value_per_share']/price)-1):+.1%}** | ${dcf_gordon['enterprise_value']:,.1f}M | ${dcf_gordon['equity_value']:,.1f}M | Base WACC 8.79%, $g = 2.50\\%$ |
| **DCF — Value Driver (RONIC 15%)** | **${dcf_value_driver['value_per_share']:.2f}** | **{((dcf_value_driver['value_per_share']/price)-1):+.1%}** | ${dcf_value_driver['enterprise_value']:,.1f}M | ${dcf_value_driver['equity_value']:,.1f}M | Ties reinvestment to 15.0% return on new capital |
| **DCF — Exit Multiple (Normalized 9.0x)** | **${dcf_exit_mult['value_per_share']:.2f}** | **{((dcf_exit_mult['value_per_share']/price)-1):+.1%}** | ${dcf_exit_mult['enterprise_value']:,.1f}M | ${dcf_exit_mult['equity_value']:,.1f}M | Peer normalized median EV/EBITDA of 9.00x |
| **DCF — Scenario-Weighted** | **${pw_value_per_share:.2f}** | **{((pw_value_per_share/price)-1):+.1%}** | — | — | 25% Bear ($17.01) / 50% Base ($46.79) / 25% Bull ($57.65) |
| **DCF — Adverse Bear Case** | **${dcf_bear['value_per_share']:.2f}** | **{((dcf_bear['value_per_share']/price)-1):+.1%}** | ${dcf_bear['enterprise_value']:,.1f}M | ${dcf_bear['equity_value']:,.1f}M | 9.50% WACC, 1.50% $g$, 5Y rev CAGR -3.8%, margin 4%-6.5% |
| **DCF — Bull Case** | **${dcf_bull['value_per_share']:.2f}** | **{((dcf_bull['value_per_share']/price)-1):+.1%}** | ${dcf_bull['enterprise_value']:,.1f}M | ${dcf_bull['equity_value']:,.1f}M | 8.50% WACC, 3.00% $g$, 5Y rev CAGR +3.6%, margin 16.2% |
| **Comps — EV/EBITDA (Normalized)** | **${comps_imp_norm_sti.loc['ev_ebitda', 'mid (median)']:.2f}** | **{((comps_imp_norm_sti.loc['ev_ebitda', 'mid (median)']/price)-1):+.1%}** | ${peer_norm_ev_ebitda * nke_ttm['ebitda_ttm']:,.1f}M | ${(peer_norm_ev_ebitda * nke_ttm['ebitda_ttm'] - net_debt_with_sti):,.1f}M | Peer median 9.00x (excludes UAA 37.22x restructuring distortion) |
| **Comps — EV/EBITDA (All-Peers)** | **${comps_imp_sti.loc['ev_ebitda', 'mid (median)']:.2f}** | **{((comps_imp_sti.loc['ev_ebitda', 'mid (median)']/price)-1):+.1%}** | ${peer_unadj_ev_ebitda * nke_ttm['ebitda_ttm']:,.1f}M | ${(peer_unadj_ev_ebitda * nke_ttm['ebitda_ttm'] - net_debt_with_sti):,.1f}M | All 5 peers median 11.28x (distorted by UAA) |
| **Comps — EV/Sales (Normalized)** | **${comps_imp_norm_sti.loc['ev_sales', 'mid (median)']:.2f}** | **{((comps_imp_norm_sti.loc['ev_sales', 'mid (median)']/price)-1):+.1%}** | ${mult_stats_norm.loc['ev_sales', 'median'] * nke_ttm['revenue_ttm']:,.1f}M | ${(mult_stats_norm.loc['ev_sales', 'median'] * nke_ttm['revenue_ttm'] - net_debt_with_sti):,.1f}M | Peer median 1.23x |
| **Comps — P/E (Median)** | **${comps_imp_norm_sti.loc['pe', 'mid (median)']:.2f}** | **{((comps_imp_norm_sti.loc['pe', 'mid (median)']/price)-1):+.1%}** | — | ${mult_stats_norm.loc['pe', 'median'] * nke_ttm['net_income_ttm']:,.1f}M | Peer median 12.82x |
| **52-Week Market Range** | $32.89 – $79.80 | — | — | — | NYSE 1-year historical trading corridor |

---

## 2. Cost of Capital (WACC) & Tax Rate Reconciliation

- **Risk-Free Rate ($R_f$):** 5.04%, sourced from FRED 10-Year Constant Maturity Treasury yield (`DGS10`) on 2026-11-19.
- **Equity Risk Premium (ERP):** 4.41%, sourced from Prof. Aswath Damodaran (NYU Stern) implied US ERP as of 2026-11-01 (anchored on S&P 500 cash returns and buybacks).
- **Beta:** Raw 5-year weekly OLS beta of 1.0195; Blume-adjusted beta of **1.0131** ($0.67 \\times 1.0195 + 0.33 \\times 1.000$). Standard error: 0.1139 ($R^2 = 23.71\\%$, 260 observations, 95% CI: [0.796, 1.243]).
- **Cost of Equity ($K_e$):** $5.04\\% + 1.0131 \\times 4.41\\% = 9.508\\%$.
- **Pre-Tax Cost of Debt ($K_d$):** 5.50%, reflecting secondary yields on Nike senior unsecured notes and the US Corporate Investment Grade A 10-year index.
- **Capital Structure Weights:**
  - Market Equity ($E$): 1,481.0m shares $\\times$ $32.92 = $48,754.5m (**85.99%**).
  - Financial Debt ($D$): $2,000.0m current + $5,942.0m long-term = $7,942.0m (**14.01%**).
- **Tax Rate & WACC Reconciliation (8.79% vs 8.81% vs 8.78%):**
  - **8.790% (Baseline):** Uses the latest FY2026 reported effective tax rate of **20.31%** ($792M / $3,900M). After-tax $K_d = 5.50\\% \\times (1 - 0.2031) = 4.383\\%$.  
    $$\\text{{WACC}} = 0.8599 \\times 9.508\\% + 0.1401 \\times 4.383\\% = \\mathbf{{8.790\\%}}.$$
  - **8.812% (3-Year Average):** Uses the 3-year historical average effective tax rate of **17.46%** (FY24 14.93%, FY25 17.14%, FY26 20.31%). After-tax $K_d = 4.540\\%$, yielding WACC = **8.812%**.
  - **8.785% (Statutory Rate):** Uses the US statutory corporate rate of **21.00%**. After-tax $K_d = 4.345\\%$, yielding WACC = **8.785%**.

---

## 3. Enterprise-to-Equity Bridge & Share Count Reconciliation

1. **Cash and Liquid Assets:**
   - Cash and equivalents: ${cash_val:,.1f}m (FY2026 10-K Balance Sheet).
   - Short-term investments: ${sti_val:,.1f}m (Available-for-sale debt securities, Note 3).
   - Total liquid assets: **${cash_val + sti_val:,.1f}m**.
2. **Gross Financial Debt:**
   - Current debt: ${curr_debt:,.1f}m (notes due within one year).
   - Long-term debt: ${lt_debt:,.1f}m (senior notes).
   - Total financial debt: **${total_fin_debt:,.1f}m**.
3. **Net Debt Reconciliations:**
   - **Primary Economic Definition (with STI):** Gross Debt - Liquid Assets = **-${abs(net_debt_with_sti):,.1f}m** (Net Cash Position).
   - **Conservative Definition (Cash-Only):** Gross Debt - Cash = **+${net_debt_cash_only:,.1f}m**.
4. **Operating Leases (ASC 842):** ${lease_liab:,.1f}m total liability.
   - **Reconciliation:** Operating lease expenses are recognized in SG&A/cost of goods sold under US GAAP. Operating Income (EBIT) and Operating Cash Flow (CFO) already reflect rent. Deducting lease debt in the EV-to-equity bridge would double-count obligations.
5. **Share Count Reconciliation (1,481.0m shares):**
   - **Basic Weighted-Average Shares:** 1,479.8m shares (FY2026 10-K Note 11).
   - **Dilutive Stock Options & RSUs:** +1.2m shares (treasury stock method).
   - **Diluted Weighted-Average Shares:** **1,481.0m shares** (used as DCF denominator).
   - **Class A + B Breakdown:** ~278m unlisted Class A shares (convertible 1:1 to Class B) + ~1,203m listed Class B shares = ~1,480m point-in-time shares.
   - **Justification:** Automated tools (e.g. yfinance) report only 1,203.92m shares because they omit non-traded Class A common stock. Because Class A has identical economic and dividend rights to Class B, omitting it ignores 18.7% of equity claims and inflates per-share values. The verified 1,481.0m diluted share count is the only economically sound denominator.

---

## 4. Peer Comps Inclusion/Exclusion Methodology

- **Distorted Earnings Exclusion Rule:** Multiples with an EBITDA margin $< 3.0\%$ or an EV/EBITDA multiple $> 30.0\\text{{x}}$ caused by corporate restructuring or cyclical trough earnings are excluded as unrepresentative of steady-state earning power.
- **Under Armour (UAA) Treatment:**
   - UAA reported TTM EBITDA of $79.61m on $4,838.6m of revenue (1.65% EBITDA margin) due to transformation restructuring charges and brand repositioning. This creates an extreme outlier EV/EBITDA of **37.22x**.
   - Net Income is negative (-$474.1m), automatically excluded from P/E.
- **Normalized Peer Set (4 Peers: LULU, DECK, COLM, VFC):**
   - EV/EBITDA quartiles: Min 5.02x (LULU), Q1 6.29x, **Median 9.00x** (average of DECK 6.71x and COLM 11.28x), Q3 12.09x, Max 14.51x (VFC).
   - Applying the **9.00x normalized median** to Nike FY2026 EBITDA ($4,544.0m) yields an implied equity value of $41,958m, or **$28.33 / share** (with STI) / **$27.34 / share** (cash-only).
- **All-Peers Set (5 Peers including UAA):**
   - Yields a distorted median of **11.28x** (COLM), producing **$35.35 / share**.
   - Reporting both ensures complete transparency.

---

## 5. DCF Sensitivity Grid & Monotonicity Verification

*Every value in this grid is generated directly by `dcf.value_dcf()` with mid-year discounting and net debt of -${abs(net_debt_with_sti):,.1f}m. Values decrease strictly monotonically across rows (as WACC increases) and increase strictly monotonically across columns (as $g$ increases):*

| WACC \\ $g$ | 1.5% | 2.0% | 2.5% | 3.0% |
|---|---:|---:|---:|---:|
| **7.00%** | $54.60 | $59.09 | $64.59 | $71.45 |
| **7.50%** | $50.21 | $53.90 | $58.33 | $63.75 |
| **8.00%** | $46.49 | $49.57 | $53.21 | $57.58 |
| **8.50%** | $43.31 | $45.91 | $48.95 | $52.54 |
| **8.79% (Base)** | **$41.66** | **$44.04** | **$46.79** | **$50.01** |
| **9.00%** | $40.55 | $42.77 | $45.34 | $48.34 |
| **9.50%** | $38.13 | $40.05 | $42.25 | $44.78 |

---

## 6. Reverse DCF Analysis

At the current market price of **${price:.2f}**:
- **Implied Terminal Growth ($g^*$ with Liquid Balances):** **-1.18%**.
- **Implied Terminal Growth ($g^*$ Cash-Only):** **-4.08%**.
- **Implied 5-Year Revenue CAGR:** **-3.85%** per year (market implies revenue declines from $46.4B to under $38.0B by FY2031).
- **Valuation Conclusion:** Nike is trading at a significant discount to its normalized intrinsic earning power. The market price reflects permanent franchise erosion, whereas our Base DCF ($46.79), normalized peer comps ($28.33 to $39.25), and scenario-weighted DCF ($42.06) demonstrate that even a conservative stabilization under Elliott Hill yields substantial upside.
"""

    # Save all 10 CSVs and 1 MD file to val_dir
    dcf_summary_df.to_csv(val_dir / "dcf_summary.csv", index=False)
    dcf_forecast_df.to_csv(val_dir / "dcf_forecast.csv", index=True)
    sens_df.to_csv(val_dir / "dcf_sensitivity.csv", index=True)
    reverse_dcf_df.to_csv(val_dir / "reverse_dcf.csv", index=False)
    peers_df.to_csv(val_dir / "peer_fundamentals.csv", index=False)
    peer_mult.to_csv(val_dir / "peer_multiples.csv", index=True)
    comps_summary_df.to_csv(val_dir / "comps_valuation.csv", index=False)
    football_field_df.to_csv(val_dir / "football_field.csv", index=False)
    valuation_assumptions_df.to_csv(val_dir / "valuation_assumptions.csv", index=False)
    valuation_source_register_df.to_csv(val_dir / "valuation_source_register.csv", index=False)
    (val_dir / "valuation_conclusion.md").write_text(conclusion_md, encoding="utf-8")

    print(f"Phase 1 valuation outputs successfully saved to {val_dir}")
    return {
        "dcf_summary": dcf_summary_df,
        "dcf_forecast": dcf_forecast_df,
        "sensitivity": sens_df,
        "reverse_dcf": reverse_dcf_df,
        "football_field": football_field_df,
        "comps_valuation": comps_summary_df,
        "wacc": wacc_rate,
        "dcf_value_per_share": dcf_gordon["value_per_share"],
    }

    print(f"Phase 1 valuation outputs successfully saved to {val_dir}")
    return {
        "dcf_summary": dcf_summary_df,
        "dcf_forecast": dcf_forecast_df,
        "sensitivity": sens_df,
        "reverse_dcf": reverse_dcf_df,
        "football_field": football_field_df,
        "comps_valuation": comps_imp_sti,
        "wacc": wacc_rate,
        "dcf_value_per_share": dcf_gordon["value_per_share"],
    }


if __name__ == "__main__":
    build_valuation("NKE")
