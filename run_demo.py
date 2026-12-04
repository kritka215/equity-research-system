"""
End-to-end demo on SYNTHETIC data (works offline):
  performance -> default drivers -> bull/base/bear forecast -> WACC -> DCF -> sensitivity ->
  scenario valuation -> reverse DCF -> comps.
Swap `hist` for your real canonical frame (adapters.load_company_annual) and the market inputs for live ones
(market_data.market_snapshot / estimate_beta / get_risk_free) to run it on Nike.
"""
import pandas as pd
from erp_core.synthetic import make_synthetic_company, make_synthetic_peers
from erp_core.schema import finalize
from erp_core import performance as perf, forecast as fc, dcf, comps

pd.set_option("display.width", 200, "display.float_format", lambda x: f"{x:,.4f}")

hist = finalize(make_synthetic_company())
P = perf.run_performance(hist, include_leases_in_debt=False)
print("\n== SUMMARY RATIOS (decimals) ==\n", P["summary"])
print("\n== DUPONT RECON ERROR (should be ~0) ==\n", P["dupont"]["recon_error_3step"].tail(3))

a = fc.derive_default_assumptions(hist, horizon=5)
scen = fc.default_scenarios(a)
runs = {k: fc.run_forecast(hist, v) for k, v in scen.items()}
base = runs["base"]
print("\n== BASE: INCOME ==\n", base.income[["revenue", "gross_margin", "ebit", "ebit_margin", "net_income", "eps"]])
print("\n== BASE: BALANCE CHECK (must be ~0) ==", base.max_balance_error)
print("warnings:", base.warnings)

# ---- market inputs (PLACEHOLDERS: replace with live data + verified share count)
price, shares_m = 75.0, float(hist["shares_diluted"].iloc[-1])
mcap = price * shares_m
b = hist.iloc[-1]
fin_debt = b["long_term_debt"] + b["current_debt"]
net_debt = fin_debt - b["cash"] - b["short_term_investments"]      # leases excluded (US GAAP, rent is in FCFF)
w = dcf.wacc(dcf.WACCInputs(risk_free=0.042, beta=1.05, equity_risk_premium=0.045, pre_tax_cost_of_debt=0.05,
                            tax_rate=0.17, market_cap=mcap, debt=fin_debt))
print("\n== WACC ==\n", {k: round(v, 4) for k, v in w.items()})

common = dict(valuation_date="2026-11-21", fy_end_month=5, net_debt=net_debt, shares_m=shares_m)
v = dcf.dcf_from_forecast(base, w["wacc"], 0.025, terminal_method="value_driver", ronic=0.15, **common)
print(f"\n== DCF (base) == value/share {v['value_per_share']:.2f} | market {price:.2f} | TV share {v['terminal_value_share']:.0%}"
      f" | implied exit EV/EBITDA {v['implied_exit_ev_ebitda']:.1f}x")
print(v["schedule"][["fraction", "t_cashflow", "fcff", "pv"]])
print("\n== SENSITIVITY (WACC x g) ==\n",
      dcf.sensitivity_wacc_growth(base.fcff["fcff"], w["wacc"], 0.025, **common))
print("\n== SCENARIOS ==\n",
      dcf.scenario_valuation(runs, {"bear": .25, "base": .5, "bull": .25}, w["wacc"], 0.025, **common))
print("\nmarket-implied terminal growth:",
      dcf.implied_terminal_growth(price, base.fcff["fcff"], w["wacc"], **common))

# ---- comps
pm = comps.compute_multiples(make_synthetic_peers())
st = comps.multiple_stats(pm)
print("\n== PEER MULTIPLE STATS ==\n", st)
ttm = dict(revenue_ttm=hist["revenue"].iloc[-1], ebitda_ttm=P["derived"]["ebitda"].iloc[-1],
           ebit_ttm=hist["operating_income"].iloc[-1], net_income_ttm=hist["net_income"].iloc[-1],
           book_equity=hist["equity"].iloc[-1])
imp = comps.implied_valuation(ttm, st, net_debt, shares_m)
print("\n== COMPS IMPLIED VALUE / SHARE ==\n", imp)
