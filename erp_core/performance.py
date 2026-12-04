"""
FINANCIAL PERFORMANCE ENGINE (annual + TTM).
Convention: every ratio is stored as a DECIMAL (0.0670 = 6.70%). Format only in the display layer.
Average-balance ratios use (opening + closing)/2 and therefore need consecutive fiscal years.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def _c(df: pd.DataFrame, name: str) -> pd.Series:
    return df[name] if name in df.columns else pd.Series(np.nan, index=df.index, name=name)


def sdiv(a: pd.Series, b: pd.Series) -> pd.Series:
    return a / b.where(b != 0)


def avg(s: pd.Series) -> pd.Series:
    return (s + s.shift(1)) / 2


def check_consecutive(df: pd.DataFrame) -> None:
    gaps = df.index.to_series().diff().dropna()
    if (gaps != 1).any():
        raise ValueError(f"Fiscal years are not consecutive: {list(df.index)}. Average-balance ratios would be wrong.")


# ----------------------------------------------------------------- derived building blocks
def add_derived(df: pd.DataFrame, include_leases_in_debt: bool = False) -> pd.DataFrame:
    """
    EBITDA, net debt, effective tax, NOPAT, invested capital, FCF.

    LEASE NOTE (important): under US GAAP, operating-lease cost sits INSIDE operating income,
    so EBITDA / FCFF are already after rent. Adding lease liabilities to net debt in that case
    double-counts. Under IFRS 16 (e.g. Adidas, Indian IFRS/Ind AS companies) lease depreciation and
    interest are excluded from EBITDA, so leases SHOULD be treated as debt. Set the flag per company.
    """
    check_consecutive(df)
    d = df.sort_index().copy()
    d["ebitda"] = _c(d, "operating_income") + _c(d, "da")
    d["fin_debt"] = _c(d, "current_debt").fillna(0) + _c(d, "long_term_debt").fillna(0)
    d["total_debt"] = d["fin_debt"] + (_c(d, "lease_liabilities").fillna(0) if include_leases_in_debt else 0)
    d["cash_and_sti"] = _c(d, "cash").fillna(0) + _c(d, "short_term_investments").fillna(0)
    d["net_debt"] = d["total_debt"] - d["cash_and_sti"]
    d["effective_tax_rate"] = sdiv(_c(d, "tax_expense"), _c(d, "pretax_income")).clip(0, 0.5)
    d["nopat"] = _c(d, "operating_income") * (1 - d["effective_tax_rate"])
    d["invested_capital"] = _c(d, "equity") + d["total_debt"] - d["cash_and_sti"]
    d["fcf"] = _c(d, "cfo") - _c(d, "capex").abs()
    return d


# ----------------------------------------------------------------- ratios
def ratios(d: pd.DataFrame) -> pd.DataFrame:
    """Profitability, returns, efficiency, liquidity, leverage, cash flow. Expects add_derived() output."""
    r = pd.DataFrame(index=d.index)
    rev = _c(d, "revenue")
    r["gross_margin"] = sdiv(_c(d, "gross_profit"), rev)
    r["ebit_margin"] = sdiv(_c(d, "operating_income"), rev)
    r["ebitda_margin"] = sdiv(d["ebitda"], rev)
    r["net_margin"] = sdiv(_c(d, "net_income"), rev)
    r["sga_pct_revenue"] = sdiv(_c(d, "sga"), rev)
    r["roa"] = sdiv(_c(d, "net_income"), avg(_c(d, "total_assets")))
    r["roe"] = sdiv(_c(d, "net_income"), avg(_c(d, "equity")))
    r["roic"] = sdiv(d["nopat"], avg(d["invested_capital"]))
    r["asset_turnover"] = sdiv(rev, avg(_c(d, "total_assets")))
    r["inventory_turnover"] = sdiv(_c(d, "cost_of_revenue"), avg(_c(d, "inventory")))
    r["receivables_turnover"] = sdiv(rev, avg(_c(d, "receivables")))
    cl = _c(d, "current_liabilities")
    r["current_ratio"] = sdiv(_c(d, "current_assets"), cl)
    r["quick_ratio"] = sdiv(_c(d, "current_assets") - _c(d, "inventory"), cl)
    r["cash_ratio"] = sdiv(d["cash_and_sti"], cl)          # includes short-term investments
    r["debt_to_equity"] = sdiv(d["total_debt"], _c(d, "equity"))
    r["liabilities_to_assets"] = sdiv(_c(d, "total_liabilities"), _c(d, "total_assets"))
    r["net_debt_to_ebitda"] = sdiv(d["net_debt"], d["ebitda"])
    r["interest_coverage"] = sdiv(_c(d, "operating_income"), _c(d, "interest_expense").abs())
    r["fcf_margin"] = sdiv(d["fcf"], rev)
    r["cfo_to_net_income"] = sdiv(_c(d, "cfo"), _c(d, "net_income"))
    r["capex_to_cfo"] = sdiv(_c(d, "capex").abs(), _c(d, "cfo"))
    return r


# ----------------------------------------------------------------- DuPont
def dupont(d: pd.DataFrame) -> pd.DataFrame:
    """
    3-step: ROE = net margin x asset turnover x equity multiplier  (average balances)
    5-step: ROE = tax burden x interest burden x EBIT margin x asset turnover x equity multiplier
    Includes a reconciliation column; it must be ~0 by algebra, so non-zero = data problem.
    """
    out = pd.DataFrame(index=d.index)
    rev, ni = _c(d, "revenue"), _c(d, "net_income")
    ebit, ebt = _c(d, "operating_income"), _c(d, "pretax_income")
    aa, ae = avg(_c(d, "total_assets")), avg(_c(d, "equity"))
    out["net_margin"] = sdiv(ni, rev)
    out["asset_turnover"] = sdiv(rev, aa)
    out["equity_multiplier"] = sdiv(aa, ae)
    out["roe_3step"] = out["net_margin"] * out["asset_turnover"] * out["equity_multiplier"]
    out["tax_burden"] = sdiv(ni, ebt)
    out["interest_burden"] = sdiv(ebt, ebit)       # includes other income/expense, not just interest
    out["ebit_margin"] = sdiv(ebit, rev)
    out["roe_5step"] = (out["tax_burden"] * out["interest_burden"] * out["ebit_margin"]
                        * out["asset_turnover"] * out["equity_multiplier"])
    out["roe_direct"] = sdiv(ni, ae)
    out["recon_error_3step"] = out["roe_3step"] - out["roe_direct"]
    return out


# ----------------------------------------------------------------- growth
def growth(d: pd.DataFrame, cols=("revenue", "gross_profit", "operating_income", "net_income", "cfo", "fcf", "eps_diluted")):
    g = pd.DataFrame(index=d.index)
    for c in cols:
        if c in d.columns:
            s = d[c]
            g[f"{c}_yoy"] = s.pct_change(fill_method=None).where(s.shift(1) > 0)  # undefined off a <=0 base
    return g


def cagr(s: pd.Series, years: int) -> float:
    s = s.dropna()
    if len(s) <= years or s.iloc[-years - 1] <= 0 or s.iloc[-1] <= 0:
        return np.nan
    return (s.iloc[-1] / s.iloc[-years - 1]) ** (1 / years) - 1


# ----------------------------------------------------------------- working capital
def working_capital(d: pd.DataFrame, basis: str = "year_end", days: int = 365) -> pd.DataFrame:
    """
    DSO/DIO/DPO/CCC. basis='year_end' matches how the forecast model applies the drivers;
    'average' is the textbook analytic version. Do not mix the two between history and forecast.
    """
    f = (lambda s: s) if basis == "year_end" else avg
    rev, cogs = _c(d, "revenue"), _c(d, "cost_of_revenue")
    w = pd.DataFrame(index=d.index)
    w["dso"] = sdiv(f(_c(d, "receivables")), rev) * days
    w["dio"] = sdiv(f(_c(d, "inventory")), cogs) * days
    w["dpo"] = sdiv(f(_c(d, "accounts_payable")), cogs) * days
    w["ccc"] = w["dso"] + w["dio"] - w["dpo"]
    w["trade_working_capital"] = _c(d, "receivables") + _c(d, "inventory") - _c(d, "accounts_payable")
    w["twc_pct_revenue"] = sdiv(w["trade_working_capital"], rev)
    return w


# ----------------------------------------------------------------- cash flow quality
def cash_flow_quality(d: pd.DataFrame) -> pd.DataFrame:
    q = pd.DataFrame(index=d.index)
    ni, cfo, aa = _c(d, "net_income"), _c(d, "cfo"), avg(_c(d, "total_assets"))
    q["cfo_to_net_income"] = sdiv(cfo, ni)
    q["fcf_conversion"] = sdiv(d["fcf"], ni)
    q["fcf_margin"] = sdiv(d["fcf"], _c(d, "revenue"))
    q["capex_to_cfo"] = sdiv(_c(d, "capex").abs(), cfo)
    q["capex_to_da"] = sdiv(_c(d, "capex").abs(), _c(d, "da"))
    q["sloan_accruals"] = sdiv(ni - cfo, aa)    # high positive = earnings not backed by cash (observation, not accusation)
    q["sbc_pct_revenue"] = sdiv(_c(d, "sbc"), _c(d, "revenue"))
    return q


# ----------------------------------------------------------------- TTM from quarterly data
def ttm(q: pd.DataFrame, flow_cols: list[str], stock_cols: list[str]) -> pd.DataFrame:
    """
    Trailing-twelve-month figures from STANDALONE quarters. Requires columns fiscal_year, fiscal_quarter.
    A TTM value is produced only if the 4 quarters are truly consecutive (no gaps).
    Flows are summed; balance-sheet items take the latest quarter. Replaces the x4 annualisation.
    """
    x = q.sort_values(["fiscal_year", "fiscal_quarter"]).reset_index(drop=True)
    seq = x["fiscal_year"] * 4 + x["fiscal_quarter"]
    ok = seq.diff(3) == 3
    out = x[["fiscal_year", "fiscal_quarter"]].copy()
    for c in flow_cols:
        out[c] = x[c].rolling(4, min_periods=4).sum().where(ok)
    for c in stock_cols:
        out[c] = x[c]
    return out


def summary_table(d: pd.DataFrame, r: pd.DataFrame, last_n: int = 5) -> pd.DataFrame:
    cols = ["gross_margin", "ebit_margin", "net_margin", "roe", "roic", "asset_turnover",
            "current_ratio", "net_debt_to_ebitda", "fcf_margin", "cfo_to_net_income"]
    cols = [c for c in cols if c in r.columns]
    out = r[cols].tail(last_n).T
    out.index.name = "metric"
    return out


def run_performance(df: pd.DataFrame, include_leases_in_debt: bool = False) -> dict:
    d = add_derived(df, include_leases_in_debt)
    r = ratios(d)
    return {"derived": d, "ratios": r, "dupont": dupont(d), "growth": growth(d),
            "working_capital": working_capital(d), "cash_flow_quality": cash_flow_quality(d),
            "summary": summary_table(d, r)}
