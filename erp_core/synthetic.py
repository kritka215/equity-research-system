"""
SYNTHETIC, Nike-LIKE data for testing the pipeline offline. NOT real Nike figures.
Built to be internally consistent (assets = liabilities + equity) so it exercises the code paths.
"""
import numpy as np
import pandas as pd


def make_synthetic_company(years=range(2017, 2027), seed=1) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rev0, growth = 34000.0, [0.06, 0.07, 0.04, -0.03, 0.18, 0.04, 0.06, 0.00, -0.10, 0.00]
    gm = [0.443, 0.443, 0.441, 0.435, 0.446, 0.436, 0.446, 0.440, 0.430, 0.425]
    sga = [0.335, 0.346, 0.340, 0.347, 0.340, 0.334, 0.335, 0.350, 0.350, 0.345]
    rows, rev, equity_prev = [], rev0, None
    for i, y in enumerate(years):
        rev = rev * (1 + growth[i]) if i else rev0
        cogs = rev * (1 - gm[i])
        sga_v = rev * sga[i]
        ebit = rev - cogs - sga_v
        da = rev * 0.025
        int_exp = 0.04 * 8000
        pretax = ebit - int_exp + 150
        tax = pretax * 0.17
        ni = pretax - tax
        ar, inv, ap = rev * 0.11, cogs * 0.27, cogs * 0.12
        ppe, cash, sti = rev * 0.14, rev * 0.12, rev * 0.08
        other_a = rev * 0.20
        assets = cash + sti + ar + inv + ppe + other_a
        debt_lt, debt_c, leases = 8000.0, 0.0, 3000.0
        other_l = rev * 0.12
        liab = ap + debt_lt + debt_c + leases + other_l
        rows.append(dict(
            fiscal_year=y, revenue=rev, cost_of_revenue=cogs, gross_profit=rev - cogs, sga=sga_v,
            operating_income=ebit, interest_expense=int_exp, interest_income=150, pretax_income=pretax,
            tax_expense=tax, net_income=ni, eps_diluted=ni / 1600, shares_diluted=1600 * (0.99 ** i),
            cash=cash, short_term_investments=sti, receivables=ar, inventory=inv,
            current_assets=cash + sti + ar + inv + rev * 0.04, ppe_net=ppe, total_assets=assets,
            accounts_payable=ap, current_liabilities=ap + other_l * 0.6 + debt_c, current_debt=debt_c,
            long_term_debt=debt_lt, lease_liabilities=leases, total_liabilities=liab, equity=assets - liab,
            cfo=ni + da - rev * 0.01 + rng.normal(0, 40), capex=rev * 0.03, da=da, sbc=rev * 0.012,
            dividends=ni * 0.35, buybacks=ni * 0.55))
    return pd.DataFrame(rows).set_index("fiscal_year")


def make_synthetic_peers() -> pd.DataFrame:
    return pd.DataFrame([
        dict(ticker="P1", market_cap=40000, total_debt=1500, cash=2500, revenue_ttm=11000, ebitda_ttm=3900, ebit_ttm=3400, net_income_ttm=2500, book_equity=5000),
        dict(ticker="P2", market_cap=9000, total_debt=500, cash=900, revenue_ttm=5400, ebitda_ttm=1500, ebit_ttm=1300, net_income_ttm=900, book_equity=2800),
        dict(ticker="P3", market_cap=3000, total_debt=1200, cash=300, revenue_ttm=3300, ebitda_ttm=450, ebit_ttm=330, net_income_ttm=-80, book_equity=1100),
        dict(ticker="P4", market_cap=1500, total_debt=1800, cash=400, revenue_ttm=5500, ebitda_ttm=520, ebit_ttm=380, net_income_ttm=120, book_equity=300),
        dict(ticker="P5", market_cap=6000, total_debt=800, cash=700, revenue_ttm=3200, ebitda_ttm=700, ebit_ttm=620, net_income_ttm=430, book_equity=2100),
    ])
