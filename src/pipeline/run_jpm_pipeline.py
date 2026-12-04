"""
JPMorgan Chase & Co. (JPM) Limited Banking Valuation Pipeline.

Uses erp_core.banking (performance + Residual Income valuation) alongside
universal market_data / market_intel components. Completely separated from
industrial FCFF DCF. Outputs strictly to data/processed/jpm/.
"""
from __future__ import annotations

import sys
from pathlib import Path
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from erp_core import market_data as md, market_intel as mi
from erp_core.banking import compute_banking_performance, residual_income_valuation, sensitivity_ke_roe
from src.fundamentals.jpm_normalization import build_jpm_normalized


def main() -> None:
    cfg = yaml.safe_load((ROOT / "config/JPM.yaml").read_text(encoding="utf-8"))
    ticker = cfg["ticker"]
    as_of = cfg["as_of"]
    mkt_cfg = cfg["market"]
    bcfg = cfg["banking_valuation"]

    jpm_dir = ROOT / "data/processed/jpm"
    val_dir = jpm_dir / "valuation"
    val_dir.mkdir(parents=True, exist_ok=True)

    # ── 1. Banking Ingestion & Performance ───────────────────────────────
    _, hist = build_jpm_normalized()
    perf_df = compute_banking_performance(hist)
    perf_df.to_csv(jpm_dir / "banking_performance.csv", index=True)

    latest = hist.iloc[-1]
    bv_0 = float(latest["common_equity"])
    tce_0 = float(latest["tangible_common_equity"])
    shares_m = float(latest["shares_ending"]) if pd.notna(latest["shares_ending"]) else float(latest["shares_diluted"])

    # ── 2. Universal Market Data -> Cost of Equity (Ke) ──────────────────
    price_cache = ROOT / "data/raw/prices"
    jpm_px_raw = md.get_prices(ticker, start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    sp_px_raw = md.get_prices(cfg["benchmark"], start=cfg["history_start"], end="2026-11-21", cache_dir=price_cache, max_age_days=30)
    jpm_px, _ = mi.validate_price_df(jpm_px_raw, ticker, as_of=as_of)
    sp_px, _ = mi.validate_price_df(sp_px_raw, cfg["benchmark"], as_of=as_of)

    ref_price = float(jpm_px.loc[pd.Timestamp(as_of), "Close"])
    jpm_w = md.to_returns(jpm_px[jpm_px.index >= mkt_cfg["beta_start"]], freq="W")
    sp_w = md.to_returns(sp_px[sp_px.index >= mkt_cfg["beta_start"]], freq="W")
    beta_stats = md.estimate_beta(jpm_w, sp_w, years=5)

    rf = float(mkt_cfg["risk_free_fallback"])
    erp = float(mkt_cfg["equity_risk_premium"])
    ke = rf + float(beta_stats["beta_blume"]) * erp

    # ── 3. Residual Income Valuation (Common Equity Basis) ───────────────
    ri_res = residual_income_valuation(
        bv_0=bv_0,
        shares_m=shares_m,
        ke=ke,
        forecast_roe=list(bcfg["forecast_roe"]),
        payout_ratio=float(bcfg["payout_ratio"]),
        terminal_roe=float(bcfg["terminal_roe"]),
        terminal_growth=float(bcfg["terminal_growth"]),
        start_year=2026,
    )
    ri_res["schedule"].to_csv(val_dir / "residual_income_schedule.csv", index=False)

    sens_grid = sensitivity_ke_roe(
        bv_0=bv_0,
        shares_m=shares_m,
        ke_center=ke,
        forecast_roe=list(bcfg["forecast_roe"]),
        payout_ratio=float(bcfg["payout_ratio"]),
        terminal_roe_center=float(bcfg["terminal_roe"]),
        terminal_growth=float(bcfg["terminal_growth"]),
        start_year=2026,
    )
    sens_grid.to_csv(val_dir / "residual_income_sensitivity.csv")

    sum_df = pd.DataFrame([{
        "methodology": "Residual Income (Common Equity, USD)",
        "bv_0_usd_m": round(bv_0, 1),
        "tce_0_usd_m": round(tce_0, 1),
        "shares_m": round(shares_m, 2),
        "rf": round(rf, 4),
        "beta_blume": round(float(beta_stats["beta_blume"]), 3),
        "erp": round(erp, 4),
        "cost_of_equity": round(ke, 4),
        "terminal_roe": float(bcfg["terminal_roe"]),
        "terminal_g": float(bcfg["terminal_growth"]),
        "pv_ri_explicit_usd_m": round(ri_res["pv_ri_explicit"], 1),
        "pv_terminal_ri_usd_m": round(ri_res["pv_terminal_ri"], 1),
        "equity_value_usd_m": round(ri_res["equity_value"], 1),
        "implied_p_bv": round(ri_res["implied_p_bv"], 2),
        "value_per_share_usd": round(ri_res["value_per_share"], 2),
        "market_price_usd": round(ref_price, 2),
    }])
    sum_df.to_csv(val_dir / "residual_income_summary.csv", index=False)

    p25 = perf_df.loc[2025]
    (val_dir / "valuation_report.md").write_text(
        f"""# JPMORGAN CHASE & CO. (JPM) — RESIDUAL INCOME VALUATION REPORT

**Valuation Date:** {as_of} | **Reference Price:** ${ref_price:.2f} | **Ending Common Shares:** {shares_m:,.2f}M  
**Accounting Basis:** US GAAP Bank (`CIK 0000019617`, FY2025 10-K); CET1 & RWA marked `unavailable_in_companyfacts_json`.  
**FY2025 Banking Performance:** NII = ${p25['net_interest_income']:,.1f}M | NIM (on Avg Assets) = {p25['nim_on_avg_assets']:.2%} | ROE = {p25['roe']:.2%} | ROTCE = {p25['rotce']:.2%} | Cost-to-Income = {p25['cost_to_income_ratio']:.2%}.  
**Cost of Equity (`Ke`):** US 10Y Treasury `DGS10` = {rf:.2%} + Blume Beta (`{beta_stats['beta_blume']:.3f}` vs `^GSPC`) × US ERP (`{erp:.2%}`) = **`{ke:.2%}`**.  
**Residual Income Bridge:** Starting Common Book Value `BV_0` = ${bv_0:,.1f}M + PV(Explicit RI) = ${ri_res['pv_ri_explicit']:,.1f}M + PV(Terminal RI) = ${ri_res['pv_terminal_ri']:,.1f}M = **Equity Value ${ri_res['equity_value']:,.1f}M** (`{ri_res['implied_p_bv']:.2f}x P/BV`).  
**Implied Value per Share:** **${ri_res['value_per_share']:.2f}/share** vs Market Price **${ref_price:.2f}**.
""",
        encoding="utf-8",
    )
    print(f"JPMorgan Chase (JPM) banking pipeline complete -> {jpm_dir}")
    print(f"  Ke: {ke:.2%} | Residual Income Value: ${ri_res['value_per_share']:.2f}/sh (P/BV {ri_res['implied_p_bv']:.2f}x) vs Market ${ref_price:.2f}")


if __name__ == "__main__":
    main()
