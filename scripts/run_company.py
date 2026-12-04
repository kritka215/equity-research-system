"""Run the company-agnostic equity research core on one company's annual data."""
from __future__ import annotations

import argparse
import json
import sys
from datetime import date, datetime
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from erp_core.adapters import get_statement
from erp_core.schema import validate_for_forecast
from erp_core import performance as perf, forecast as fc, dcf, market_data as md, comps


def _save_frame(frame: pd.DataFrame, path: Path) -> None:
    frame.to_csv(path, index=True)


def _market_inputs(cfg: dict, cache_dir: Path) -> tuple[dict, dict]:
    ticker = cfg["ticker"]
    market_cfg = cfg.get("market", {})
    shares_override = market_cfg.get("shares_override_m")
    snap = md.market_snapshot(ticker, shares_override_m=shares_override)
    if not snap.get("price") or not snap.get("shares_m") or not np.isfinite(snap.get("shares_m", np.nan)):
        raise RuntimeError("Market snapshot did not return a valid price and share count.")

    benchmark = cfg.get("benchmark", "^GSPC")
    stock_prices = md.get_prices(ticker, start=market_cfg.get("beta_start", "2021-01-01"), cache_dir=cache_dir)
    market_prices = md.get_prices(benchmark, start=market_cfg.get("beta_start", "2021-01-01"), cache_dir=cache_dir)
    stock_ret = md.to_returns(stock_prices, freq="W")
    market_ret = md.to_returns(market_prices, freq="W")
    beta_stats = md.estimate_beta(stock_ret, market_ret, years=5)
    beta = float(beta_stats["beta_blume"])

    rf = md.get_risk_free(default=market_cfg.get("risk_free_fallback"))
    erp = float(market_cfg["equity_risk_premium"])
    kd = float(market_cfg["pre_tax_cost_of_debt"])
    return snap, {"beta": beta, "beta_stats": beta_stats, "risk_free": rf,
                  "erp": erp, "pre_tax_cost_of_debt": kd}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--ticker", default="NKE")
    parser.add_argument("--as-of", default=None, help="Optional point-in-time date YYYY-MM-DD")
    args = parser.parse_args()

    ticker = args.ticker.upper()
    config_path = ROOT / "config" / f"{ticker}.yaml"
    if not config_path.exists():
        raise FileNotFoundError(f"Company config not found: {config_path}")
    cfg = yaml.safe_load(config_path.read_text(encoding="utf-8"))
    outdir = ROOT / "data" / "processed" / ticker.lower()
    outdir.mkdir(parents=True, exist_ok=True)
    cache_dir = ROOT / "data" / "raw" / "prices"

    print(f"\n{'=' * 68}\n{ticker} | EQUITY RESEARCH CORE\n{'=' * 68}")
    hist = get_statement(ticker, "annual", basis="latest", as_of=args.as_of, root=ROOT)
    _save_frame(hist, outdir / "canonical_annual_history.csv")
    print(f"Loaded {len(hist)} annual periods: FY{hist.index.min()}–FY{hist.index.max()}")
    print(f"Canonical columns: {', '.join(hist.columns)}")

    # Performance module
    performance = perf.run_performance(
        hist, include_leases_in_debt=bool(cfg.get("include_leases_in_debt", False))
    )
    for name in ("derived", "ratios", "dupont", "growth", "working_capital", "cash_flow_quality", "summary"):
        obj = performance[name]
        if isinstance(obj, pd.DataFrame):
            _save_frame(obj, outdir / f"performance_{name}.csv")
    print("\nPerformance analysis saved.")

    missing = validate_for_forecast(hist)
    coverage = pd.DataFrame({"required_for_forecast": [
        "revenue", "cost_of_revenue", "sga", "net_income", "cash", "receivables",
        "inventory", "ppe_net", "total_assets", "accounts_payable", "long_term_debt",
        "equity", "cfo", "capex", "da"
    ]})
    coverage["present"] = coverage["required_for_forecast"].isin(hist.columns)
    coverage.to_csv(outdir / "forecast_input_coverage.csv", index=False)
    if missing:
        print("\nFORECAST NOT RUN — missing required inputs:")
        for col in missing:
            print(f"  - {col}")
        print("Performance outputs are saved. Add the missing SEC tag mapping; do not estimate or plug it.")
        return

    # Forecast, bull/base/bear scenarios
    fcfg = cfg.get("forecast", {})
    base_assumptions = fc.derive_default_assumptions(
        hist, horizon=int(fcfg.get("horizon", 5)),
        long_run_growth=float(fcfg.get("long_run_growth", 0.03)),
    )
    scenarios = fc.default_scenarios(base_assumptions)
    runs = {name: fc.run_forecast(hist, assumptions) for name, assumptions in scenarios.items()}
    probabilities = cfg.get("scenario_probabilities", {"bear": .25, "base": .50, "bull": .25})
    for name, result in runs.items():
        _save_frame(result.income, outdir / f"forecast_{name}_income.csv")
        _save_frame(result.balance, outdir / f"forecast_{name}_balance.csv")
        _save_frame(result.cashflow, outdir / f"forecast_{name}_cashflow.csv")
        _save_frame(result.fcff, outdir / f"forecast_{name}_fcff.csv")
        (outdir / f"forecast_{name}_warnings.txt").write_text("\n".join(result.warnings), encoding="utf-8")
        print(f"{name.upper()} forecast balance error: {result.max_balance_error:,.6f}")

    # Market data and WACC
    snapshot, mkt = _market_inputs(cfg, cache_dir)
    base = runs["base"]
    latest = hist.iloc[-1]
    debt = float(latest.get("current_debt", 0) + latest.get("long_term_debt", 0))
    if cfg.get("include_leases_in_debt", False):
        debt += float(latest.get("lease_liabilities", 0))
    net_debt = debt - float(latest.get("cash", 0)) - float(latest.get("short_term_investments", 0))
    tax_rate = float(base_assumptions.tax_rate)
    market_cap = float(snapshot["price"] * snapshot["shares_m"])
    wacc_inputs = dcf.WACCInputs(
        risk_free=mkt["risk_free"], beta=mkt["beta"],
        equity_risk_premium=mkt["erp"], pre_tax_cost_of_debt=mkt["pre_tax_cost_of_debt"],
        tax_rate=tax_rate, market_cap=market_cap, debt=debt,
    )
    wacc_result = dcf.wacc(wacc_inputs)

    valuation_date = market_cfg_date = cfg.get("valuation_date") or date.today().isoformat()
    common = dict(
        valuation_date=valuation_date,
        fy_end_month=int(cfg.get("fy_end_month", 12)),
        label_offset=int(cfg.get("fy_label_offset", 0)),
        net_debt=net_debt,
        shares_m=float(snapshot["shares_m"]),
        mid_year=True,
    )
    terminal_growth = float(fcfg.get("terminal_growth", 0.025))
    headline = dcf.dcf_from_forecast(
        base, wacc_result["wacc"], terminal_growth,
        terminal_method="gordon", **common,
    )
    sensitivity = dcf.sensitivity_wacc_growth(
        base.fcff["fcff"], wacc_result["wacc"], terminal_growth, **common
    )
    scenario_values = dcf.scenario_valuation(
        runs, probabilities, wacc_result["wacc"], terminal_growth, **common
    )
    reverse_g = dcf.implied_terminal_growth(
        float(snapshot["price"]), base.fcff["fcff"], wacc_result["wacc"], **common
    )

    _save_frame(sensitivity, outdir / "dcf_sensitivity_per_share.csv")
    _save_frame(scenario_values, outdir / "dcf_scenario_valuation.csv")
    _save_frame(headline["schedule"], outdir / "dcf_discount_schedule.csv")
    pd.DataFrame([{k: v for k, v in headline.items() if not isinstance(v, (pd.DataFrame, pd.Series))}]).to_csv(
        outdir / "dcf_valuation_summary.csv", index=False
    )

    # Peer comps are intentionally not populated with yfinance fundamentals. A peer file must
    # be built from the same SEC pipeline / definitions before this module produces a fair comparison.
    peer_path = ROOT / "data" / "processed" / "peer_fundamentals.csv"
    if peer_path.exists():
        peer_rows = pd.read_csv(peer_path)
        peer_multiples = comps.compute_multiples(peer_rows)
        stats = comps.multiple_stats(peer_multiples)
        _save_frame(peer_multiples, outdir / "comps_peer_multiples.csv")
        _save_frame(stats, outdir / "comps_multiple_stats.csv")
        ttm = {
            "revenue_ttm": float(hist["revenue"].iloc[-1]),
            "ebitda_ttm": float(performance["derived"]["ebitda"].iloc[-1]),
            "ebit_ttm": float(hist["operating_income"].iloc[-1]),
            "net_income_ttm": float(hist["net_income"].iloc[-1]),
            "book_equity": float(hist["equity"].iloc[-1]),
        }
        implied = comps.implied_valuation(ttm, stats, net_debt, float(snapshot["shares_m"]))
        _save_frame(implied, outdir / "comps_implied_value_per_share.csv")
    else:
        print("\nCOMPS SKIPPED: data/processed/peer_fundamentals.csv not found. No peer fundamentals fabricated.")

    metadata = {
        "ticker": ticker, "valuation_date": valuation_date,
        "market_snapshot": snapshot, "market_inputs": mkt,
        "wacc": wacc_result, "net_debt_usd_m": net_debt,
        "terminal_growth": terminal_growth,
        "terminal_method": "gordon",
        "implied_value_per_share": headline["value_per_share"],
        "market_price": snapshot["price"], "reverse_dcf_implied_terminal_growth": reverse_g,
        "forecast_warnings": {k: v.warnings for k, v in runs.items()},
        "methodology_flags": [
            "yfinance market snapshot is unofficial; verify price and diluted share count",
            "ERP and pre-tax cost of debt are config inputs; record and refresh their sources",
            "forecast drivers are mechanical defaults until replaced by company guidance and analyst research",
            "scenario shifts are package defaults and require written narratives",
            "peer comps only run when peer_fundamentals.csv is supplied from consistent fundamentals",
            "US GAAP operating leases excluded from net debt unless config explicitly includes them",
        ],
    }
    (outdir / "run_metadata.json").write_text(json.dumps(metadata, indent=2, default=str), encoding="utf-8")
    print("\nVALUATION SUMMARY")
    print(f"Price: {snapshot['price']:.2f} | Shares: {snapshot['shares_m']:.2f}m ({snapshot['shares_source']})")
    print(f"Beta (Blume): {mkt['beta']:.3f} | Risk-free: {mkt['risk_free']:.2%} | ERP: {mkt['erp']:.2%}")
    print(f"WACC: {wacc_result['wacc']:.2%} | Net debt: ${net_debt:,.1f}m")
    print(f"DCF value/share: ${headline['value_per_share']:.2f} | TV share: {headline['terminal_value_share']:.1%}")
    print(f"Reverse DCF implied terminal growth: {reverse_g if reverse_g is not None else 'not solvable'}")
    print(f"\nOutputs: {outdir}")


if __name__ == "__main__":
    main()
