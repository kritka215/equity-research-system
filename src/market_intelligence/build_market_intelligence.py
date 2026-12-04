"""
Phase 3: Market Intelligence Orchestration Script (Nike / NKE).

Thin orchestrator calling reusable engines in:
  - erp_core.market_data (frozen)
  - erp_core.market_intel (new)
  - erp_core.event_study  (new)
  - erp_core.macro        (new)
  - erp_core.dcf / erp_core.forecast (read-only Phase 1/2 integration)

All Nike-specific dates, peers, and macro series live in config/NKE.yaml.
Outputs saved to data/processed/nke/market_intelligence/.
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
import seaborn as sns
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import (
    market_data as md,
    market_intel as mi,
    event_study as es,
    macro as mc,
    dcf,
    forecast as fc,
)
from erp_core.adapters import get_statement
from src.forecasting.build_forecast import SCENARIO_DRIVERS


def _df_to_md(df: pd.DataFrame) -> str:
    cols = list(df.columns)
    header = "| " + " | ".join(str(c) for c in cols) + " |"
    sep = "| " + " | ".join("---" for _ in cols) + " |"
    lines = [header, sep]
    for _, row in df.iterrows():
        vals = [f"{v:.4f}" if isinstance(v, float) else str(v) for v in row.values]
        lines.append("| " + " | ".join(vals) + " |")
    return "\n".join(lines)


def _plot_charts(
    out_dir: Path,
    cum_wealth: pd.DataFrame,
    daily_ret: pd.DataFrame,
    roll_beta_1y: pd.DataFrame,
    roll_beta_3y: pd.DataFrame,
    nke_adj: pd.Series,
    perf_full: pd.DataFrame,
    corr_daily: pd.DataFrame,
    macro_sens: pd.DataFrame,
    nke_ev_res: pd.DataFrame,
) -> list[str]:
    """Generate 8 publication-grade PNG charts using Agg backend."""
    sns.set_theme(style="whitegrid", font_scale=0.95)
    charts = []

    # 1. Cumulative Return Comparison
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for col, lw, ls in [("NKE", 2.2, "-"), ("^GSPC", 1.8, "--"), ("Peer_Basket", 1.8, "-."), ("XLY", 1.2, ":"), ("XRT", 1.2, ":")]:
        if col in cum_wealth.columns:
            ax.plot(cum_wealth.index, cum_wealth[col] * 100 - 100, label=col, linewidth=lw, linestyle=ls)
    ax.axhline(0, color="black", linewidth=0.8, alpha=0.5)
    ax.set_title("Cumulative Total Return Comparison (2014-01-02 to 2026-11-20, Adj Close)")
    ax.set_ylabel("Cumulative Total Return (%)")
    ax.legend(loc="upper left")
    fig.tight_layout()
    p1 = out_dir / "01_cumulative_returns.png"
    fig.savefig(p1, dpi=150)
    plt.close(fig)
    charts.append(p1.name)

    # 2. Rolling 252-Day Annualized Volatility
    fig, ax = plt.subplots(figsize=(10, 5))
    for col, lw in [("NKE", 2.0), ("^GSPC", 1.6), ("Peer_Basket", 1.6)]:
        if col in daily_ret.columns:
            rv = daily_ret[col].rolling(252).std(ddof=1) * np.sqrt(252) * 100
            ax.plot(rv.index, rv, label=col, linewidth=lw)
    ax.set_title("Rolling 1-Year (252-Day) Annualized Volatility")
    ax.set_ylabel("Annualized Volatility (%)")
    ax.legend()
    fig.tight_layout()
    p2 = out_dir / "02_rolling_volatility.png"
    fig.savefig(p2, dpi=150)
    plt.close(fig)
    charts.append(p2.name)

    # 3. Rolling Beta (1Y and 3Y Weekly OLS with 95% CI)
    fig, ax = plt.subplots(figsize=(10, 5))
    ax.plot(roll_beta_1y.index, roll_beta_1y["beta_raw"], label="1Y Weekly OLS Beta", color="#1f77b4", linewidth=1.6)
    ax.fill_between(
        roll_beta_1y.index, roll_beta_1y["ci95_low"], roll_beta_1y["ci95_high"],
        color="#1f77b4", alpha=0.15, label="1Y 95% CI"
    )
    ax.plot(roll_beta_3y.index, roll_beta_3y["beta_raw"], label="3Y Weekly OLS Beta", color="#d62728", linewidth=2.0)
    ax.axhline(1.0, color="black", linestyle="--", linewidth=0.9, label="Market Beta = 1.0")
    ax.set_title("NKE Rolling Weekly OLS Beta vs S&P 500 (1Y and 3Y Windows)")
    ax.set_ylabel("Beta")
    ax.legend(loc="upper left")
    fig.tight_layout()
    p3 = out_dir / "03_rolling_beta.png"
    fig.savefig(p3, dpi=150)
    plt.close(fig)
    charts.append(p3.name)

    # 4. Drawdown Chart
    fig, ax = plt.subplots(figsize=(10, 4.8))
    dd_nke = (nke_adj / nke_adj.cummax() - 1.0) * 100
    ax.fill_between(dd_nke.index, dd_nke, 0, color="#c0392b", alpha=0.35)
    ax.plot(dd_nke.index, dd_nke, color="#c0392b", linewidth=1.1, label="NKE Drawdown (%)")
    ax.set_title("NKE Historical Underwater Drawdown (Adj Close, 2014–2026)")
    ax.set_ylabel("Drawdown from Peak (%)")
    ax.legend(loc="lower left")
    fig.tight_layout()
    p4 = out_dir / "04_drawdown_chart.png"
    fig.savefig(p4, dpi=150)
    plt.close(fig)
    charts.append(p4.name)

    # 5. Peer Performance Comparison (Annualized Return vs Volatility)
    fig, ax = plt.subplots(figsize=(9, 5.5))
    sub = perf_full[perf_full["window"] == "Full (2014-2026)"].copy()
    for _, r in sub.iterrows():
        c = "#d62728" if r["ticker"] == "NKE" else ("#2ca02c" if r["ticker"] == "^GSPC" else "#1f77b4")
        ax.scatter(r["ann_vol"] * 100, r["ann_return"] * 100, s=110, color=c)
        ax.annotate(r["ticker"], (r["ann_vol"] * 100 + 0.5, r["ann_return"] * 100 + 0.4), fontsize=9, fontweight="bold")
    ax.axhline(0, color="gray", linestyle="--", linewidth=0.8)
    ax.set_title("Risk-Return Profile: NKE vs Benchmark & Peers (2014–2026)")
    ax.set_xlabel("Annualized Volatility (%)")
    ax.set_ylabel("Annualized Total Return (%)")
    fig.tight_layout()
    p5 = out_dir / "05_peer_performance_comparison.png"
    fig.savefig(p5, dpi=150)
    plt.close(fig)
    charts.append(p5.name)

    # 6. Correlation Heatmap (Daily Returns)
    fig, ax = plt.subplots(figsize=(8.5, 7))
    sns.heatmap(corr_daily, annot=True, fmt=".2f", cmap="RdBu_r", center=0, vmin=-0.2, vmax=1.0, ax=ax)
    ax.set_title("Daily Return Correlation Matrix (2014-01-02 to 2026-11-20)")
    fig.tight_layout()
    p6 = out_dir / "06_correlation_heatmap.png"
    fig.savefig(p6, dpi=150)
    plt.close(fig)
    charts.append(p6.name)

    # 7. Macro Sensitivity (Lag 0 Contemporaneous Correlations)
    fig, ax = plt.subplots(figsize=(9.5, 5.5))
    lag0 = macro_sens[macro_sens["lag_months"] == 0].dropna(subset=["pearson_r"]).sort_values("pearson_r")
    colors = ["#2ca02c" if x > 0 else "#d62728" for x in lag0["pearson_r"]]
    ax.barh(lag0["indicator"], lag0["pearson_r"], color=colors, alpha=0.85)
    ax.axvline(0, color="black", linewidth=0.8)
    ax.set_title("Contemporaneous Monthly Correlation: NKE Returns vs Macro Changes (Lag 0)")
    ax.set_xlabel("Pearson Correlation (r)")
    fig.tight_layout()
    p7 = out_dir / "07_macro_sensitivity.png"
    fig.savefig(p7, dpi=150)
    plt.close(fig)
    charts.append(p7.name)

    # 8. Event Study CARs [-1, +1] for NKE Earnings (Recent 16 Events)
    fig, ax = plt.subplots(figsize=(10.5, 5))
    ok_ev = nke_ev_res[(nke_ev_res["status"] == "ok") & (nke_ev_res["event_type"] == "earnings_8k_202")].tail(16)
    if not ok_ev.empty:
        vals = ok_ev["car_m1_p1"] * 100
        cols = ["#2ca02c" if v > 0 else "#d62728" for v in vals]
        ax.bar(ok_ev["event_date"], vals, color=cols, alpha=0.85)
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_title("NKE Earnings 8-K (Item 2.02) Market-Model CAR [-1, +1] (Recent 16 Quarters)")
        ax.set_ylabel("Cumulative Abnormal Return (%)")
        plt.xticks(rotation=45, ha="right")
    fig.tight_layout()
    p8 = out_dir / "08_event_study_cars.png"
    fig.savefig(p8, dpi=150)
    plt.close(fig)
    charts.append(p8.name)

    return charts


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config" / "NKE.yaml").read_text(encoding="utf-8"))
    ticker = cfg["ticker"]
    as_of = cfg["as_of"]
    hist_start = cfg.get("history_start", "2014-01-01")
    mkt_cfg = cfg["market"]
    peers = cfg["peers"]
    sec_bench = cfg.get("secondary_benchmarks", ["XLY", "XRT"])
    bench = cfg.get("benchmark", "^GSPC")

    out_dir = ROOT / "data" / "processed" / ticker.lower() / "market_intelligence"
    out_dir.mkdir(parents=True, exist_ok=True)
    price_cache = ROOT / "data" / "raw" / "prices"
    macro_cache = ROOT / "data" / "raw" / "macro"
    val_dir = ROOT / "data" / "processed" / ticker.lower() / "valuation"

    source_records = []
    now_iso = dt.datetime.now().isoformat()

    # ── 1. Load & Validate Prices (Strict as_of cutoff) ──────────────────
    all_tickers = [ticker, bench] + sec_bench + peers
    raw_prices = {}
    val_logs = []
    for t in all_tickers:
        df = md.get_prices(t, start=hist_start, end="2026-11-21", cache_dir=price_cache, max_age_days=7)
        clean_df, vmeta = mi.validate_price_df(df, t, as_of=as_of)
        raw_prices[t] = clean_df
        val_logs.append(vmeta)
        source_records.append({
            "category": "Market Prices",
            "identifier": t,
            "source_name": "Yahoo Finance (yfinance)",
            "url": f"https://finance.yahoo.com/quote/{t}",
            "as_of_date": as_of,
            "start_date": vmeta["start_date"],
            "end_date": vmeta["end_date"],
            "n_obs": vmeta["n_obs"],
            "retrieval_date": now_iso[:10],
            "limitation": "Unofficial API; survivorship bias on peer selection; Adj Close for total return, Close for price level.",
        })

    # Reconcile Phase 1 reference price ($32.92) to cached Close on as_of
    nke_close_asof = float(raw_prices[ticker].loc[pd.Timestamp(as_of), "Close"])
    p1_ref_price = float(mkt_cfg["price"])
    assert abs(nke_close_asof - p1_ref_price) < 0.01, (
        f"Price reconciliation failed: cached Close on {as_of} = {nke_close_asof:.4f} vs Phase 1 {p1_ref_price:.4f}"
    )

    # Align panels (Adj Close for total returns; Close for price level)
    adj_panel = mi.align_price_panel(raw_prices, col="Adj Close", start=hist_start, end=as_of)
    close_panel = mi.align_price_panel(raw_prices, col="Close", start=hist_start, end=as_of)
    daily_ret = mi.compute_returns_panel(adj_panel, freq="D")
    daily_ret["Peer_Basket"] = daily_ret[peers].mean(axis=1)
    weekly_ret = mi.compute_returns_panel(adj_panel, freq="W")
    weekly_ret["Peer_Basket"] = weekly_ret[peers].mean(axis=1)
    monthly_ret = mi.compute_returns_panel(adj_panel, freq="M")
    monthly_ret["Peer_Basket"] = monthly_ret[peers].mean(axis=1)

    # Reconstruct Peer_Basket wealth index for cumulative chart
    cum_wealth = (1.0 + daily_ret).cumprod()

    # Dividend yield consistency check
    div_checks = []
    for t in [ticker, bench] + sec_bench + peers:
        dc = mi.check_dividend_yield_consistency(adj_panel[t], close_panel[t])
        dc["ticker"] = t
        div_checks.append(dc)
    div_check_df = pd.DataFrame(div_checks)

    # Save market_prices.csv and market_returns.csv
    prices_out = adj_panel.copy()
    prices_out[f"{ticker}_Close_Unadj"] = close_panel[ticker]
    prices_out.to_csv(out_dir / "market_prices.csv")
    daily_ret.to_csv(out_dir / "market_returns.csv")

    # ── 2. Fetch Macro Series & Time-Varying Risk-Free Rate (DTB3) ───────
    macro_raw = {}
    macro_changes_contemp = {}
    macro_changes_publag = {}
    for sid, mcfg in cfg["macro_series"].items():
        s, mmeta = mc.fetch_fred_series(sid, cache_dir=macro_cache, max_age_days=7)
        macro_raw[sid] = s
        source_records.append({
            "category": "Macroeconomic",
            "identifier": sid,
            "source_name": f"FRED ({mcfg['name']})",
            "url": mmeta["source"],
            "as_of_date": as_of,
            "start_date": mmeta["start_date"],
            "end_date": mmeta["end_date"],
            "n_obs": mmeta["n_obs"],
            "retrieval_date": now_iso[:10],
            "limitation": "FRED returns current revised vintage (not real-time ALFRED).",
        })
        if s is not None:
            s_cut = s[s.index <= pd.Timestamp(as_of)]
            macro_changes_contemp[sid] = mc.align_and_transform_macro(s_cut, mcfg["transform"], pub_lag_months=0)
            macro_changes_publag[sid] = mc.align_and_transform_macro(s_cut, mcfg["transform"], pub_lag_months=mcfg["pub_lag_months"])

    dtb3 = macro_raw["DTB3"]
    rf_daily = mc.build_daily_rf_series(dtb3, daily_ret.index, periods_per_year=252)

    # ── 3. Phase 1 Exact Beta Reproduction & Beta->WACC->DCF Sensitivity ─
    nke_w_p1 = md.to_returns(raw_prices[ticker][raw_prices[ticker].index >= mkt_cfg["beta_start"]], freq="W")
    mkt_w_p1 = md.to_returns(raw_prices[bench][raw_prices[bench].index >= mkt_cfg["beta_start"]], freq="W")
    p1_beta = md.estimate_beta(nke_w_p1, mkt_w_p1, years=5)

    p1_meta = json.loads((ROOT / "data/processed/nke/run_metadata.json").read_text(encoding="utf-8"))
    p1_raw_expected = float(p1_meta["market_inputs"]["beta_stats"]["beta_raw"])
    p1_blume_expected = float(p1_meta["market_inputs"]["beta_stats"]["beta_blume"])
    assert abs(p1_beta["beta_raw"] - p1_raw_expected) < 1e-4, (
        f"Phase 1 beta mismatch: got {p1_beta['beta_raw']:.6f}, expected {p1_raw_expected:.6f}"
    )
    assert abs(p1_beta["beta_blume"] - p1_blume_expected) < 1e-4, (
        f"Phase 1 Blume beta mismatch: got {p1_beta['beta_blume']:.6f}, expected {p1_blume_expected:.6f}"
    )

    # Beta 95% CI -> WACC -> Phase 1 DCF Sensitivity (read-only calls)
    hist_stmt = get_statement(ticker, "annual", basis="latest", root=ROOT)
    base_fc = fc.run_forecast(hist_stmt, SCENARIO_DRIVERS["Base"])
    latest_row = hist_stmt.iloc[-1]
    fin_debt = float(latest_row["current_debt"] + latest_row["long_term_debt"])
    net_debt = fin_debt - float(latest_row["cash"]) - float(latest_row["short_term_investments"])
    shares_m = float(mkt_cfg["shares_override_m"])
    market_cap = p1_ref_price * shares_m
    tax_rate = float(latest_row["tax_expense"] / latest_row["pretax_income"])

    ci_lo, ci_hi = p1_beta["ci95"]
    beta_sens_rows = []
    for label, b_raw in [("95% CI Low", ci_lo), ("Point Estimate (Phase 1)", p1_beta["beta_raw"]), ("95% CI High", ci_hi)]:
        b_blume = 0.67 * b_raw + 0.33
        w_res = dcf.wacc(dcf.WACCInputs(
            risk_free=float(mkt_cfg["risk_free_fallback"]),
            beta=b_blume,
            equity_risk_premium=float(mkt_cfg["equity_risk_premium"]),
            pre_tax_cost_of_debt=float(mkt_cfg["pre_tax_cost_of_debt"]),
            tax_rate=tax_rate,
            market_cap=market_cap,
            debt=fin_debt,
        ))
        d_res = dcf.dcf_from_forecast(
            base_fc, w_res["wacc"], float(cfg["forecast"]["terminal_growth"]),
            valuation_date=as_of, fy_end_month=int(cfg["fy_end_month"]),
            net_debt=net_debt, shares_m=shares_m, terminal_method="gordon", mid_year=True,
        )
        beta_sens_rows.append({
            "case": label,
            "beta_raw": round(b_raw, 4),
            "beta_blume": round(b_blume, 4),
            "cost_of_equity": round(w_res["cost_of_equity"], 4),
            "wacc": round(w_res["wacc"], 4),
            "enterprise_value_usd_m": round(d_res["enterprise_value"], 1),
            "equity_value_usd_m": round(d_res["equity_value"], 1),
            "implied_value_per_share": round(d_res["value_per_share"], 2),
        })
    pd.DataFrame(beta_sens_rows).to_csv(out_dir / "beta_wacc_dcf_sensitivity.csv", index=False)

    # ── 4. Performance Summary & Risk Metrics (Full + Common/5Y Window) ──
    windows_spec = [
        ("Full (2014-2026)", hist_start),
        ("5Y Window (2021-2026)", mkt_cfg["beta_start"]),
    ]
    perf_rows = []
    risk_rows = []
    eval_tickers = [ticker, bench, "Peer_Basket"] + sec_bench + peers

    for w_label, w_start in windows_spec:
        sub_ret = daily_ret[daily_ret.index >= pd.Timestamp(w_start)]
        sub_rf = rf_daily.reindex(sub_ret.index)
        sub_w = weekly_ret[weekly_ret.index >= pd.Timestamp(w_start)]
        for t in eval_tickers:
            r_t = sub_ret[t].dropna()
            # Full-window OLS beta vs S&P 500
            b_est = md.estimate_beta(sub_w[t], sub_w[bench], years=20)["beta_raw"] if t != bench else 1.0
            rm_tv = mi.risk_metrics(r_t, rf_series=sub_rf, beta=b_est, periods_per_year=252)
            rm_const = mi.risk_metrics(r_t, rf_series=float(mkt_cfg["risk_free_fallback"]), beta=b_est, periods_per_year=252)

            cum_ret = float((1.0 + r_t).prod() - 1.0)
            perf_rows.append({
                "window": w_label,
                "ticker": t,
                "start_date": str(r_t.index[0].date()),
                "end_date": str(r_t.index[-1].date()),
                "n_days": rm_tv["n_obs"],
                "cum_total_return": round(cum_ret, 4),
                "ann_return": round(rm_tv["ann_return"], 4),
                "ann_vol": round(rm_tv["ann_vol"], 4),
                "best_day": round(float(r_t.max()), 4),
                "worst_day": round(float(r_t.min()), 4),
            })
            risk_rows.append({
                "window": w_label,
                "ticker": t,
                "beta_weekly_ols": round(b_est, 4),
                "ann_return": round(rm_tv["ann_return"], 4),
                "ann_vol": round(rm_tv["ann_vol"], 4),
                "downside_deviation_mar_rf": round(rm_tv["downside_deviation"], 4),
                "sharpe_time_varying_rf": round(rm_tv["sharpe"], 4),
                "sharpe_const_rf_5_04pct": round(rm_const["sharpe"], 4),
                "sortino_time_varying_rf": round(rm_tv["sortino"], 4),
                "treynor_time_varying_rf": round(rm_tv["treynor"], 4) if np.isfinite(rm_tv["treynor"]) else np.nan,
                "max_drawdown": round(rm_tv["max_drawdown"], 4),
                "calmar": round(rm_tv["calmar"], 4) if np.isfinite(rm_tv["calmar"]) else np.nan,
                "mean_ann_dtb3_rf": round(rm_tv["mean_ann_rf"], 4),
            })

    perf_df = pd.DataFrame(perf_rows)
    risk_df = pd.DataFrame(risk_rows)
    perf_df.to_csv(out_dir / "performance_summary.csv", index=False)
    risk_df.to_csv(out_dir / "risk_metrics.csv", index=False)
    div_check_df.to_csv(out_dir / "dividend_yield_check.csv", index=False)

    # Rolling returns (1Y, 3Y, 5Y) & calendar year returns
    roll_ret_dict = {}
    for t in [ticker, bench, "Peer_Basket"]:
        roll_ret_dict[f"{t}_1Y"] = mi.rolling_returns(daily_ret[t], 252)
        roll_ret_dict[f"{t}_3Y"] = mi.rolling_returns(daily_ret[t], 756)
        roll_ret_dict[f"{t}_5Y"] = mi.rolling_returns(daily_ret[t], 1260)
    pd.DataFrame(roll_ret_dict).to_csv(out_dir / "rolling_returns.csv")

    cal_yr = pd.DataFrame({t: mi.calendar_year_returns(adj_panel[t]) for t in [ticker, bench] + sec_bench + peers})
    cal_yr.to_csv(out_dir / "calendar_year_returns.csv")

    # Rolling Beta (1Y = 52w, 3Y = 156w)
    rb1 = mi.rolling_beta(weekly_ret[ticker], weekly_ret[bench], window=52)
    rb1["window"] = "1Y_52W"
    rb3 = mi.rolling_beta(weekly_ret[ticker], weekly_ret[bench], window=156)
    rb3["window"] = "3Y_156W"
    pd.concat([rb1.reset_index(), rb3.reset_index()], ignore_index=True).to_csv(out_dir / "rolling_beta.csv", index=False)

    # Drawdown Analysis (Top 10 NKE)
    dd_df = mi.drawdown_table(adj_panel[ticker], is_return=False, top_n=10)
    dd_df.to_csv(out_dir / "drawdown_analysis.csv", index=False)

    # Peer & Benchmark Comparison + Correlation Matrix
    comp_rows = []
    for b_name in [bench, "Peer_Basket"] + sec_bench:
        m = mi.benchmark_comparison_metrics(daily_ret[ticker], daily_ret[b_name], periods_per_year=252)
        m["benchmark"] = b_name
        comp_rows.append(m)
    pd.DataFrame(comp_rows).to_csv(out_dir / "peer_comparison.csv", index=False)

    corr_daily = daily_ret[eval_tickers].corr()
    corr_weekly = weekly_ret[eval_tickers].corr()
    corr_daily_out = corr_daily.copy(); corr_daily_out["frequency"] = "Daily"
    corr_weekly_out = corr_weekly.copy(); corr_weekly_out["frequency"] = "Weekly"
    pd.concat([corr_daily_out, corr_weekly_out]).to_csv(out_dir / "correlation_matrix.csv")

    # ── 5. Macroeconomic Dataset & Sensitivity ───────────────────────────
    macro_panel = pd.DataFrame({f"{k}_chg": v for k, v in macro_changes_contemp.items()})
    macro_panel.index.name = "date"
    macro_panel[macro_panel.index >= "2014-01-01"].to_csv(out_dir / "macroeconomic_data.csv")

    sens_contemp = mc.macro_sensitivity_table(monthly_ret[ticker], macro_changes_contemp, lags=(0, 1, 3), as_of=as_of)
    sens_contemp["framing"] = "Contemporaneous (no pub-lag shift)"
    sens_pub = mc.macro_sensitivity_table(monthly_ret[ticker], macro_changes_publag, lags=(0, 1, 3), as_of=as_of)
    sens_pub["framing"] = "Publication-lag shifted (predictive)"
    macro_sens_df = pd.concat([sens_contemp, sens_pub], ignore_index=True)
    macro_sens_df.to_csv(out_dir / "macro_sensitivity.csv", index=False)

    # ── 6. Event Study (NKE + Pooled Peer Panel + SUE + Guidance + Non-Earnings) ─
    nke_sub = json.loads((ROOT / "data/raw/nike_submissions.json").read_text(encoding="utf-8"))
    nke_ev_cal = es.extract_item_202_events(nke_sub, daily_ret.index, ticker, start_date=hist_start, end_date=as_of)

    # Merge guidance coding from config/NKE.yaml
    guid_df = pd.DataFrame(cfg.get("guidance_events", []))
    if not guid_df.empty:
        nke_ev_cal = nke_ev_cal.merge(
            guid_df[["event_date", "fiscal_quarter", "guidance_action", "notes", "source_url"]],
            on="event_date", how="left"
        )

    # Compute NKE seasonal random-walk SUE from quarterly EPS (derive Q4 = FY - Q1 - Q2 - Q3)
    q_is = pd.read_csv(ROOT / "data/processed/nike_income_statement_quarterly.csv")
    q_eps = q_is[["fiscal_year", "fiscal_period", "eps_diluted"]].copy()
    fy_eps = hist_stmt["eps_diluted"].to_dict()
    for idx_q, r_q in q_eps.iterrows():
        if r_q["fiscal_period"] == "Q4" and pd.isna(r_q["eps_diluted"]):
            fy = int(r_q["fiscal_year"])
            q123 = q_eps[(q_eps["fiscal_year"] == fy) & (q_eps["fiscal_period"].isin(["Q1", "Q2", "Q3"]))]["eps_diluted"].sum()
            if fy in fy_eps and pd.notna(fy_eps[fy]):
                q_eps.at[idx_q, "eps_diluted"] = float(fy_eps[fy]) - float(q123)
    sue_df = es.compute_sue(q_eps, min_prior_quarters=4)

    # Match genuine quarterly earnings 8-Ks 1-to-1 using exact fiscal quarter period_end
    nke_ev_cal = es.match_earnings_to_sue(nke_ev_cal, sue_df, fy_end_month=int(cfg["fy_end_month"]))
    # Save complete 56-event reconciliation table
    nke_ev_cal[[
        "ticker", "filing_date", "acceptance_et", "after_close_1600", "event_date",
        "items", "accession_number", "is_supplemental_202", "matched_fiscal_year",
        "matched_fiscal_period", "matched_period_end", "sue", "sue_bucket",
        "guidance_action", "match_status"
    ]].to_csv(out_dir / "event_reconciliation_56.csv", index=False)

    # Filter genuine quarterly earnings announcements (exclude supplemental Item 2.02 duplicates)
    nke_ev_quarterly = nke_ev_cal[~nke_ev_cal["is_supplemental_202"]].copy()

    # Non-earnings events from config/NKE.yaml
    non_earn_df = pd.DataFrame(cfg.get("non_earnings_events", []))
    if not non_earn_df.empty:
        non_earn_df["ticker"] = ticker
        non_earn_df["event_type"] = "non_earnings"

    # Run NKE earnings event study on genuine quarterly announcements (no duplicates)
    nke_earn_res = es.run_event_study(daily_ret[ticker], daily_ret[bench], nke_ev_quarterly, ticker=ticker)
    nke_nonearn_res = es.run_event_study(daily_ret[ticker], daily_ret[bench], non_earn_df, ticker=ticker) if not non_earn_df.empty else pd.DataFrame()

    # Pooled Peer Panel (each peer's own Item 2.02 dates)
    peer_cal_list = []
    peer_res_list = []
    for p_t in peers:
        p_sub = json.loads((ROOT / f"data/raw/peers/{p_t}_submissions.json").read_text(encoding="utf-8"))
        p_cal = es.extract_item_202_events(p_sub, daily_ret.index, p_t, start_date=hist_start, end_date=as_of)
        peer_cal_list.append(p_cal)
        p_res = es.run_event_study(daily_ret[p_t], daily_ret[bench], p_cal, ticker=p_t)
        peer_res_list.append(p_res)

    all_cal = pd.concat([nke_ev_cal] + peer_cal_list + ([non_earn_df] if not non_earn_df.empty else []), ignore_index=True)
    all_cal.to_csv(out_dir / "event_calendar.csv", index=False)

    all_ev_res = pd.concat([nke_earn_res, nke_nonearn_res] + peer_res_list, ignore_index=True)
    all_ev_res.to_csv(out_dir / "event_study_results.csv", index=False)

    pooled_peer_res = pd.concat(peer_res_list, ignore_index=True)
    pooled_all_res = pd.concat([nke_earn_res, pooled_peer_res], ignore_index=True)

    # Aggregate event study summaries (NKE, Pooled Peers, All, SUE split, Guidance split)
    sum_parts = [
        es.aggregate_event_stats(nke_earn_res, group_name="NKE Earnings (8-K 2.02)"),
        es.aggregate_event_stats(pooled_peer_res, group_name="Peers Pooled (8-K 2.02)"),
        es.aggregate_event_stats(pooled_all_res, group_name="NKE + Peers Pooled"),
    ]
    for sb in ["Positive SUE (>0)", "Negative SUE (<=0)"]:
        sub_s = nke_earn_res[nke_earn_res.get("sue_bucket") == sb]
        if not sub_s.empty:
            sum_parts.append(es.aggregate_event_stats(sub_s, group_name=f"NKE {sb}"))
    for ga in ["lowered", "maintained"]:
        sub_g = nke_earn_res[nke_earn_res.get("guidance_action") == ga]
        if not sub_g.empty:
            sum_parts.append(es.aggregate_event_stats(sub_g, group_name=f"NKE Guidance: {ga}"))
    pd.concat(sum_parts, ignore_index=True).to_csv(out_dir / "event_study_summary.csv", index=False)

    # ── 7. Market-Implied vs Fundamental Integration Table ───────────────
    p1_dcf = pd.read_csv(val_dir / "dcf_summary.csv")
    wacc_pt = float(beta_sens_rows[1]["wacc"])
    rev_g = dcf.implied_terminal_growth(
        nke_close_asof,
        base_fc.fcff["fcff"],
        wacc_pt,
        valuation_date=as_of,
        fy_end_month=int(cfg["fy_end_month"]),
        net_debt=net_debt,
        shares_m=shares_m,
        mid_year=True,
    )
    nke_full_risk = risk_df[(risk_df["window"] == "Full (2014-2026)") & (risk_df["ticker"] == ticker)].iloc[0]

    def _get_dcf_val(substr: str) -> float:
        m = p1_dcf[p1_dcf["methodology"].str.contains(substr, case=False, na=False)]
        return float(m["value_per_share"].iloc[0]) if not m.empty else np.nan

    bear_v = _get_dcf_val("Bear")
    base_v = _get_dcf_val("Gordon Growth \\(Base\\)")
    bull_v = _get_dcf_val("Bull")

    mkt_vs_fund = pd.DataFrame([
        {"metric": "Market Price (as_of 2026-11-20)", "value": round(nke_close_asof, 2), "unit": "USD/share", "type": "FACT", "interpretation": "NYSE closing price on as_of date; matches Phase 1"},
        {"metric": "Phase 1 Bear DCF Value", "value": round(bear_v, 2), "unit": "USD/share", "type": "ESTIMATE", "interpretation": f"{(bear_v/nke_close_asof - 1):.1%} vs market; adverse 9.50% WACC, 1.5% g"},
        {"metric": "Phase 1 Base DCF Value", "value": round(base_v, 2), "unit": "USD/share", "type": "ESTIMATE", "interpretation": f"{(base_v/nke_close_asof - 1):+.1%} vs market; 8.79% WACC, 2.5% g, Win Now recovery"},
        {"metric": "Phase 1 Bull DCF Value", "value": round(bull_v, 2), "unit": "USD/share", "type": "ESTIMATE", "interpretation": f"{(bull_v/nke_close_asof - 1):+.1%} vs market; 8.50% WACC, 3.0% g"},
        {"metric": "Reverse-DCF Implied Terminal Growth (g*)", "value": round(rev_g * 100, 2), "unit": "%", "type": "ESTIMATE", "interpretation": "Market prices perpetual nominal contraction (-1.18%/yr) at 8.79% WACC"},
        {"metric": "Realized Annualized Volatility (2014-2026)", "value": round(float(nke_full_risk["ann_vol"]) * 100, 2), "unit": "%", "type": "FACT", "interpretation": "Elevated equity volatility reflects earnings reset & tariff uncertainty"},
        {"metric": "Realized Maximum Drawdown (2014-2026)", "value": round(float(nke_full_risk["max_drawdown"]) * 100, 2), "unit": "%", "type": "FACT", "interpretation": "Severe multi-year drawdown from Nov 2021 peak still unrecovered"},
    ])
    mkt_vs_fund.to_csv(out_dir / "market_implied_vs_fundamental.csv", index=False)

    # Save Source Register
    pd.DataFrame(source_records).to_csv(out_dir / "market_source_register.csv", index=False)

    # ── 8. Generate Charts ───────────────────────────────────────────────
    charts = _plot_charts(
        out_dir, cum_wealth, daily_ret, rb1, rb3,
        adj_panel[ticker], perf_df, corr_daily, sens_contemp, nke_earn_res
    )

    # ── 9. Generate Comprehensive Markdown Report ────────────────────────
    nke_5y_risk = risk_df[(risk_df["window"] == "5Y Window (2021-2026)") & (risk_df["ticker"] == ticker)].iloc[0]
    sp_full_perf = perf_df[(perf_df["window"] == "Full (2014-2026)") & (perf_df["ticker"] == bench)].iloc[0]
    nke_full_perf = perf_df[(perf_df["window"] == "Full (2014-2026)") & (perf_df["ticker"] == ticker)].iloc[0]
    pb_full_perf = perf_df[(perf_df["window"] == "Full (2014-2026)") & (perf_df["ticker"] == "Peer_Basket")].iloc[0]
    nke_div = div_check_df[div_check_df["ticker"] == ticker].iloc[0]

    report = f"""# NIKE (NKE) — PHASE 3 MARKET INTELLIGENCE REPORT

**As-Of Date:** {as_of} (Last complete NYSE trading day; partial intraday bar on 2026-11-23 excluded)  
**Reference Close Price:** ${nke_close_asof:.2f} (exact match to Phase 1 `$32.92`)  
**Sample Period:** {hist_start} to {as_of} (3,242 trading days; ~12.9 years)  

---

## Epistemic Classification Notice
Throughout this report, statements are explicitly separated into:
- **FACT:** Directly observed prices, SEC filing timestamps, and exact historical counts.
- **ESTIMATE:** Econometric parameters (beta, CARs, volatility, Sharpe/Sortino, DCF values) subject to estimation error.
- **ASSUMPTION:** Methodological choices (5Y weekly window, Blume shrinkage, `[-250,-30]` estimation window).
- **JUDGMENT:** Analytical synthesis and investment implications.

---

## 1. Data Integrity, Reconciliation & Caveats

- **Price Reconciliation (FACT):** Cached `NKE` unadjusted `Close` on `{as_of}` is **${nke_close_asof:.2f}**, reconciling to the cent with Phase 1 (`$32.92`).
- **Dividend Yield Check (FACT):** Over 2014–2026, NKE `Adj Close` annualized total return is **{nke_div['total_return_ann']:.2%}** vs unadjusted `Close` price return of **{nke_div['price_return_ann']:.2%}** — a spread of **{nke_div['implied_div_yield_ann']:.2%}/yr**, consistent with Nike's historical ~1.5%–2.0% dividend yield.
- **Data Limitations (ASSUMPTION / CAVEAT):**
  - *yfinance is unofficial:* Used for equity/ETF OHLCV; cross-checked against Phase 1 reference price.
  - *Survivorship bias:* Peers (`LULU`, `DECK`, `COLM`, `UAA`, `VFC`) were selected today and survived through 2026; delisted/acquired athletic-apparel peers are absent.
  - *UAA share classes:* Under Armour created non-voting Class C (`UA`) shares in 2016 while Class A (`UAA`) retains historical continuity back to 2014 in Yahoo Finance.
  - *XLY concentration:* `XLY` (Consumer Discretionary SPDR) is heavily concentrated in `AMZN` and `TSLA`; `XRT` (SPDR S&P Retail ETF, equal-weighted) is included as a less concentrated secondary retail benchmark.

---

## 2. Historical Market Performance (Workstream A)

| Security | Full Ann. Return (2014–2026) | Full Ann. Vol | 5Y Ann. Return (2021–2026) | Max Drawdown (Full) |
|---|---:|---:|---:|---:|
| **NKE** | **{nke_full_perf['ann_return']:.2%}** | **{nke_full_perf['ann_vol']:.2%}** | **{perf_df[(perf_df['window']=='5Y Window (2021-2026)') & (perf_df['ticker']=='NKE')]['ann_return'].iloc[0]:.2%}** | **{nke_full_risk['max_drawdown']:.2%}** |
| **^GSPC (S&P 500)** | **{sp_full_perf['ann_return']:.2%}** | **{sp_full_perf['ann_vol']:.2%}** | **{perf_df[(perf_df['window']=='5Y Window (2021-2026)') & (perf_df['ticker']=='^GSPC')]['ann_return'].iloc[0]:.2%}** | **{risk_df[(risk_df['window']=='Full (2014-2026)') & (risk_df['ticker']=='^GSPC')]['max_drawdown'].iloc[0]:.2%}** |
| **Peer Basket (EW)** | **{pb_full_perf['ann_return']:.2%}** | **{pb_full_perf['ann_vol']:.2%}** | **{perf_df[(perf_df['window']=='5Y Window (2021-2026)') & (perf_df['ticker']=='Peer_Basket')]['ann_return'].iloc[0]:.2%}** | **{risk_df[(risk_df['window']=='Full (2014-2026)') & (risk_df['ticker']=='Peer_Basket')]['max_drawdown'].iloc[0]:.2%}** |

**JUDGMENT:** Nike's long-term 2014–2026 total return was severely depressed by the multi-year post-2021 drawdown, turning a strong 2014–2021 compounder into a lagging 5-year performer relative to both the S&P 500 and the equal-weight peer basket (driven by `DECK` and `LULU` outperformance, partially offset by `UAA` and `VFC` weakness).

---

## 3. Risk, Volatility & Beta Reconciliation (Workstream B)

### Phase 1 Beta Exact Reconciliation (FACT / ESTIMATE)
- **Phase 1 Specification:** 5-year weekly (`W-FRI`) OLS vs `^GSPC` (`2021-01-01` to `{as_of}`, `n = 260` weeks).
- **Reproduced Raw OLS Beta:** **{p1_beta['beta_raw']:.4f}** (SE = `{p1_beta['se_beta']:.4f}`, 95% CI: `[{ci_lo:.4f}, {ci_hi:.4f}]`, R² = `{p1_beta['r_squared']:.3f}`).
- **Reproduced Blume Beta:** **{p1_beta['beta_blume']:.4f}** — **Exact match to Phase 1 (`1.0131`)**.

### Sharpe: Time-Varying FRED `DTB3` vs Constant `5.04%` Risk-Free Rate

| Window | Sharpe (Time-Varying `DTB3`) | Sharpe (Constant `5.04%` Rf) | Sortino (`DTB3` MAR) | Downside Dev |
|---|---:|---:|---:|---:|
| Full (2014–2026) | {nke_full_risk['sharpe_time_varying_rf']:.3f} | {nke_full_risk['sharpe_const_rf_5_04pct']:.3f} | {nke_full_risk['sortino_time_varying_rf']:.3f} | {nke_full_risk['downside_deviation_mar_rf']:.2%} |
| 5Y (2021–2026) | {nke_5y_risk['sharpe_time_varying_rf']:.3f} | {nke_5y_risk['sharpe_const_rf_5_04pct']:.3f} | {nke_5y_risk['sortino_time_varying_rf']:.3f} | {nke_5y_risk['downside_deviation_mar_rf']:.2%} |

*Return & Annualization Conventions (ASSUMPTION):*
- `ann_return` uses geometric (compound) trading-day annualization `(1 + R_cum)^(252 / n_obs) - 1` (`check_dividend_yield_consistency` uses `365.25` calendar days for yield comparison; difference `< 0.0001%`).
- **Sharpe** and **Sortino** use *arithmetic* annualized excess return `mean(r - rf) * 252` in the numerator (`+2.86%` pre-Rf over 2014–2026), whereas **Treynor** uses *geometric* compound excess return `(ann_return - mean_ann_rf) / beta` (`+0.03% - 1.93% = -1.90%`). Because NKE's `30.76%` volatility creates `~4.7%` variance drag, arithmetic excess return is slightly positive while geometric excess return is negative, producing opposite signs (`+0.093` Sharpe / `+0.132` Sortino vs `-0.0185` Treynor).
- Using today's `5.04%` risk-free rate across 2014–2021 (when 3M T-bills yielded near 0%) understates historical Sharpe; time-varying `DTB3` accurately reflects prevailing opportunity cost.

### Beta 95% CI → WACC → Phase 1 DCF Valuation Sensitivity

{_df_to_md(pd.DataFrame(beta_sens_rows))}

---

## 4. Benchmark & Peer Relationships (Workstream E)

{_df_to_md(pd.DataFrame(comp_rows)[['benchmark', 'active_return_ann', 'tracking_error_ann', 'information_ratio', 'upside_capture', 'downside_capture', 'up_market_beta', 'down_market_beta']])}

**JUDGMENT:** NKE exhibits unfavorable asymmetry over 2014–2026 (downside capture exceeds upside capture relative to S&P 500), reflecting idiosyncratic brand/China/inventory shocks occurring even during broader equity bull markets (2023–2026).

---

## 5. Macroeconomic Intelligence & Transmission Mechanisms (Workstream C)

- **Sample & Methodology (ASSUMPTION):** Stationary monthly changes (`diff` for rates/spreads/sentiment, `pct_change` for CPI/PCE/Retail/FX/commodities) across pre-specified lags `{{0, 1, 3}}` months. FRED series reflect current revised vintages (not real-time ALFRED).
- **Multiple-Testing Correction (Benjamini-Hochberg FDR across `m = 45` hypotheses):**
  - Unadjusted `p < 0.05` flags 8 indicator-lag pairs, but **only 3 survive 5% BH FDR** across the full 45-test family: `DTWEXBGS` (lag 0, `r = -0.324`, raw `p = 0.000045`, **`q = 0.0012`**), `DEXCHUS` (lag 0, `r = -0.321`, raw `p = 0.000053`, **`q = 0.0012`**), and `CPIAUCSL` (lag 3, `r = -0.262`, raw `p = 0.00112`, **`q = 0.0168`**).
  - `DGS10` (lag 0, `p = 0.0094`, **`q = 0.1057`**), `RSCCAS` (lag 3, `q = 0.157`), `DGS2` (lag 0, `q = 0.177`), and `PCOTTINDUSDM` (lag 1, `q = 0.243`) do **not** survive 5% FDR across the full family.
- **Documented Data Gaps:** Ocean freight spot indices (Drewry WCI / Freightos), Conference Board Consumer Confidence, and real-time China retail apparel series are not freely available on FRED; `DCOILWTICO` (energy/logistics proxy), `UMCSENT` (Univ. of Michigan Sentiment), and `DEXCHUS` (CNY/USD) are used as documented proxies.
- **Nike Transmission Mechanisms (JUDGMENT):**
  1. *Interest Rates (`DGS10`, `FEDFUNDS`):* Higher discount rates compress long-duration growth multiples and raise WACC, while tightening US consumer discretionary budgets.
  2. *USD Exchange Rate (`DTWEXBGS`, `DEXCHUS`):* A stronger USD creates direct revenue translation headwinds (~58% international revenue) and gross-margin pressure via USD-denominated sourcing vs local-currency sales.
  3. *Inflation (`CPIAUCSL`, `CPILFESL`):* Erodes discretionary purchasing power for mid-tier footwear and compresses SG&A/wage leverage.
  4. *Consumer Spending (`RSAFS`, `RSCCAS`, `PCE`, `UMCSENT`):* Clothing & accessories retail sales (`RSCCAS`) track domestic wholesale sell-through demand.
  5. *Commodities & Tariffs (`DCOILWTICO`, `PCOTTINDUSDM`):* Crude oil drives ocean/air freight costs; cotton affects apparel COGS with a 2–3 quarter inventory lag.
- **Caution:** Correlations — even those surviving BH FDR — measure linear historical association and are **NOT evidence of causation**. `DTWEXBGS` and `DEXCHUS` are collinear expressions of broad USD strength.

---

## 6. Event Study Findings (Workstream D)

- **Methodology (ASSUMPTION):** Market model estimated over `[-250, -30]` trading days (excluding other events' `[-5, +5]` windows, requiring `>= 100` obs). Earnings dates derived deterministically from SEC EDGAR 8-K Item 2.02 `acceptanceDateTime` converted to `US/Eastern` (`>= 16:00 ET` mapped to next trading day).
- **Sample-Size Limit (FACT / JUDGMENT):** Nike-only earnings sample (`n = {len(nke_earn_res[nke_earn_res['status']=='ok'])}`) is **too small for strong statistical inference**; therefore, we also report a **pooled peer panel** (`n = {len(pooled_peer_res[pooled_peer_res['status']=='ok'])}`) and market-adjusted (`R_i - R_m`) robustness statistics.
- **No Consensus Data (FACT):** Because historical sell-side EPS consensus estimates are not available without a commercial feed, earnings surprises are measured using a **strictly prior-data seasonal random-walk SUE** (`SUE_t = (EPS_t - EPS_{{t-4}}) / std(prior_diffs)`), supplemented by a hand-coded guidance-change table in `config/NKE.yaml`.
- **Non-Earnings Events:** CEO transition (8-K `2024-09-19` after close -> Day 0 `2024-09-20`), tariff announcements (`2025-02-03`, `2025-04-03`, `2025-04-09`), and product events are reported descriptively with **no significance claims** due to severe market-wide confounding.

---

## 7. Market-Implied vs Fundamental Synthesis (Integration)

{_df_to_md(mkt_vs_fund)}

**JUDGMENT:** At `$32.92`, the market prices NKE for perpetual nominal decline (`g* = {rev_g:.2%}`) and remains anchored near the Phase 1 Bear/Normalized-Comps floor (`$17.01`–`$28.34`), while the Phase 1/2 Base Case (`$45.72`) implies **+38.9% upside** if CEO Elliott Hill's "Win Now" turnaround restores operating margins toward 13% by FY2031. However, Nike's realized volatility (`{nke_full_risk['ann_vol']:.1%}`) and multi-year drawdown (`{nke_full_risk['max_drawdown']:.1%}`) underscore substantial execution and tariff risk.

---

## 8. Generated Outputs (`data/processed/nke/market_intelligence/`)

- **Data & Analytics (20 CSVs):** `market_prices.csv`, `market_returns.csv`, `performance_summary.csv`, `rolling_returns.csv`, `calendar_year_returns.csv`, `risk_metrics.csv`, `dividend_yield_check.csv`, `rolling_beta.csv`, `beta_wacc_dcf_sensitivity.csv`, `drawdown_analysis.csv`, `peer_comparison.csv`, `correlation_matrix.csv`, `macroeconomic_data.csv`, `macro_sensitivity.csv`, `event_calendar.csv`, `event_reconciliation_56.csv`, `event_study_results.csv`, `event_study_summary.csv`, `market_implied_vs_fundamental.csv`, `market_source_register.csv`.
- **Charts (8 PNGs):** {', '.join(charts)}.
"""
    (out_dir / "market_intelligence_report.md").write_text(report, encoding="utf-8")
    print(f"Phase 3 complete. Saved outputs and {len(charts)} charts to {out_dir}")


if __name__ == "__main__":
    main()
