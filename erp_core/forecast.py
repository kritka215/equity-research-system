"""
DRIVER-BASED INTEGRATED THREE-STATEMENT FORECAST.

Flow of logic (each statement feeds the others):
  Income statement  -> net income, D&A, SBC
  Balance sheet     -> receivables / inventory / payables from DSO / DIO / DPO on revenue and COGS
  Cash flow         -> CFO = NI + D&A + SBC - change in operating working capital
                       CFI = -capex ; CFF = net borrowing - dividends - buybacks
  Cash (balance sheet) = prior cash + net change in cash   <- the balancing item is NOT a plug;
  the sheet balances only if every flow is booked consistently. `check` must be ~0.

Simplifications (state these in your methodology doc):
  * Interest is computed on OPENING balances (avoids a circular reference).
  * Short-term investments, other assets, leases and other liabilities are held flat (or % of revenue
    if other_liab_pct_rev is set). Goodwill/intangible amortisation is ignored (D&A is applied to PP&E).
  * No revolver: if cash turns negative a warning is raised and you must change the financing drivers.
  * SBC is treated as a real cost (NOT added back in FCFF).
All money in USD millions, shares in millions.
"""
from __future__ import annotations
from dataclasses import dataclass, field, replace
from typing import Optional, Sequence, Union
import numpy as np
import pandas as pd

Num = Union[float, Sequence[float]]
VEC_FIELDS = ["revenue_growth", "gross_margin", "sga_pct", "da_pct", "capex_pct", "tax_rate",
              "dso", "dio", "dpo", "payout_ratio", "buyback_pct_ni", "sbc_pct",
              "net_borrowing", "share_change"]


@dataclass
class Assumptions:
    revenue_growth: Num
    gross_margin: Num
    sga_pct: Num                       # SG&A as share of revenue
    da_pct: Num                        # D&A as share of revenue
    capex_pct: Num                     # capex as share of revenue
    tax_rate: Num
    dso: Num                           # days, on revenue, year-end balance
    dio: Num                           # days, on COGS
    dpo: Num                           # days, on COGS
    payout_ratio: Num = 0.0            # dividends / net income
    buyback_pct_ni: Num = 0.0          # buybacks / net income
    sbc_pct: Num = 0.0                 # SBC / revenue (non-cash, equity-credited)
    net_borrowing: Num = 0.0           # change in financial debt, USD m
    share_change: Num = 0.0            # annual % change in diluted shares (net of dilution)
    interest_rate_debt: float = 0.04
    interest_yield_cash: float = 0.03
    other_liab_pct_rev: Optional[float] = None   # None = hold flat
    horizon: int = 5


def _vec(x: Num, n: int, name: str) -> np.ndarray:
    if np.isscalar(x):
        return np.full(n, float(x))
    arr = np.asarray(x, dtype=float)
    if arr.shape != (n,):
        raise ValueError(f"{name}: expected {n} values, got {arr.shape}")
    return arr


# ----------------------------------------------------------------- history -> default drivers
def _fade(start: float, end: float, n: int) -> np.ndarray:
    """Linear path from `start` (year 1 value) to `end` (year n value)."""
    return np.linspace(start, end, n) if n > 1 else np.array([end])


def derive_default_assumptions(hist: pd.DataFrame, horizon: int = 5, lookback: int = 3,
                               long_run_growth: float = 0.03, mean_revert_years: int = 10,
                               revert_margins: bool = True) -> Assumptions:
    """
    Mechanical, transparent starting point derived ONLY from history. These are *placeholders to be
    challenged*, not forecasts:
      growth  : average of the last `lookback` years, fading linearly to `long_run_growth`
      margins : last `lookback`-year average, reverting linearly to the `mean_revert_years` median
                (set revert_margins=False to hold flat at the recent average)
      others  : last `lookback`-year averages
    Replace with guidance / segment-level reasoning before you rely on the output.
    """
    h = hist.sort_index()
    L = h.tail(lookback)
    wide = h.tail(mean_revert_years)

    def ratio(num, den, frame):
        return (frame[num] / frame[den]).replace([np.inf, -np.inf], np.nan)

    g_hist = h["revenue"].pct_change().dropna().tail(lookback)
    g0 = float(np.clip(g_hist.mean(), -0.10, 0.15))
    rev_g = _fade(g0, long_run_growth, horizon)

    gm_recent = float(ratio("gross_profit", "revenue", L).mean()) if "gross_profit" in h else \
        float(1 - ratio("cost_of_revenue", "revenue", L).mean())
    gm_long = float(ratio("gross_profit", "revenue", wide).median()) if "gross_profit" in h else \
        float(1 - ratio("cost_of_revenue", "revenue", wide).median())
    sga_recent = float(ratio("sga", "revenue", L).mean())
    sga_long = float(ratio("sga", "revenue", wide).median())
    gm = _fade(gm_recent, gm_long, horizon) if revert_margins else np.full(horizon, gm_recent)
    sga = _fade(sga_recent, sga_long, horizon) if revert_margins else np.full(horizon, sga_recent)

    etr = (L["tax_expense"] / L["pretax_income"]).clip(0, 0.40).mean() if "pretax_income" in h \
        and L["pretax_income"].notna().all() else 0.20
    cogs = L["cost_of_revenue"]
    shares_g = h["shares_diluted"].pct_change().tail(lookback).mean() if "shares_diluted" in h else 0.0
    debt = (h["current_debt"].fillna(0) + h["long_term_debt"].fillna(0)) if "current_debt" in h else h["long_term_debt"]
    int_rate = 0.04
    if "interest_expense" in h and (debt.rolling(2).mean() > 0).any():
        ir = (h["interest_expense"] / debt.rolling(2).mean()).tail(lookback).mean()
        if np.isfinite(ir) and 0 < ir < 0.15:
            int_rate = float(ir)

    return Assumptions(
        revenue_growth=rev_g, gross_margin=gm, sga_pct=sga,
        da_pct=float(ratio("da", "revenue", L).mean()),
        capex_pct=float(ratio("capex", "revenue", L).mean()),
        tax_rate=float(etr),
        dso=float((L["receivables"] / L["revenue"] * 365).mean()),
        dio=float((L["inventory"] / cogs * 365).mean()),
        dpo=float((L["accounts_payable"] / cogs * 365).mean()),
        payout_ratio=float(np.clip(ratio("dividends", "net_income", L).mean(), 0, 1)),
        buyback_pct_ni=float(np.clip(ratio("buybacks", "net_income", L).mean(), 0, 1.5)),
        sbc_pct=float(ratio("sbc", "revenue", L).mean()),
        net_borrowing=0.0,
        share_change=float(np.clip(0.0 if pd.isna(shares_g) else shares_g, -0.05, 0.02)),
        interest_rate_debt=int_rate, interest_yield_cash=0.03, horizon=horizon)


# ----------------------------------------------------------------- scenarios
def shift(a: Assumptions, ramp: bool = True, **shifts: float) -> Assumptions:
    """
    Additive shifts to driver paths, e.g. shift(base, revenue_growth=+0.02, gross_margin=-0.01).
    ramp=True phases the shift in linearly (year 1 = 1/n of shift ... year n = full shift), which is more
    realistic than an instant step. Margins/growth are decimals; dso/dio/dpo are days.
    """
    n = a.horizon
    w = np.arange(1, n + 1) / n if ramp else np.ones(n)
    new = {}
    for k, v in shifts.items():
        if k not in VEC_FIELDS:
            raise KeyError(f"{k} is not a shiftable driver: {VEC_FIELDS}")
        new[k] = _vec(getattr(a, k), n, k) + v * w
    return replace(a, **new)


def default_scenarios(base: Assumptions) -> dict[str, Assumptions]:
    """
    PLACEHOLDER spreads. A real scenario set must be anchored in a stated narrative per case
    (e.g. bear = tariffs + weak China + persistent discounting; bull = full-price mix recovery).
    """
    return {
        "bear": shift(base, revenue_growth=-0.03, gross_margin=-0.015, sga_pct=+0.005, dio=+10),
        "base": base,
        "bull": shift(base, revenue_growth=+0.025, gross_margin=+0.012, sga_pct=-0.004, dio=-5),
    }


# ----------------------------------------------------------------- engine
@dataclass
class ForecastResult:
    income: pd.DataFrame
    balance: pd.DataFrame
    cashflow: pd.DataFrame
    fcff: pd.DataFrame
    assumptions: Assumptions
    warnings: list = field(default_factory=list)

    @property
    def max_balance_error(self) -> float:
        return float(self.balance["check"].abs().max())


def run_forecast(hist: pd.DataFrame, a: Assumptions) -> ForecastResult:
    h = hist.sort_index()
    b = h.iloc[-1]
    base_year = int(h.index[-1])
    n = a.horizon
    A = {k: _vec(getattr(a, k), n, k) for k in VEC_FIELDS}
    warn: list[str] = []

    def g(k: str) -> float:
        return float(b[k]) if k in b.index and pd.notna(b[k]) else 0.0

    # ---- opening balance sheet (with explicit "other" balancing buckets so the base year ties)
    cash0, sti0, ar0, inv0, ppe0 = g("cash"), g("short_term_investments"), g("receivables"), g("inventory"), g("ppe_net")
    assets0, equity0 = g("total_assets"), g("equity")
    ap0, debt0, lease0 = g("accounts_payable"), g("current_debt") + g("long_term_debt"), g("lease_liabilities")
    liab0 = assets0 - equity0
    other_assets = assets0 - (cash0 + sti0 + ar0 + inv0 + ppe0)
    other_liab0 = liab0 - (ap0 + debt0 + lease0)
    if other_assets < 0 or other_liab0 < 0:
        warn.append(f"Opening 'other' buckets negative (other_assets={other_assets:,.0f}, other_liab={other_liab0:,.0f}). "
                    "Check units / tags (e.g. missing goodwill, leases or current liabilities).")
    shares0 = g("shares_diluted") or np.nan

    prev = dict(rev=g("revenue"), cash=cash0, ar=ar0, inv=inv0, ppe=ppe0, ap=ap0, debt=debt0,
                ol=other_liab0, eq=equity0, shares=shares0)
    inc, bal, cf, fc = [], [], [], []
    bal.append(dict(year=base_year, cash=cash0, sti=sti0, receivables=ar0, inventory=inv0, ppe=ppe0,
                    other_assets=other_assets, total_assets=assets0, payables=ap0, debt=debt0,
                    leases=lease0, other_liab=other_liab0, total_liab=liab0, equity=equity0,
                    total_liab_equity=liab0 + equity0, check=assets0 - liab0 - equity0))

    for i in range(n):
        y = base_year + 1 + i
        rev = prev["rev"] * (1 + A["revenue_growth"][i])
        cogs = rev * (1 - A["gross_margin"][i])
        gp = rev - cogs
        sga = rev * A["sga_pct"][i]
        ebit = gp - sga
        da = rev * A["da_pct"][i]
        ebitda = ebit + da
        int_exp = a.interest_rate_debt * prev["debt"]
        int_inc = a.interest_yield_cash * (prev["cash"] + sti0)
        pretax = ebit - int_exp + int_inc
        tax = max(pretax, 0) * A["tax_rate"][i]
        ni = pretax - tax
        div = max(ni, 0) * A["payout_ratio"][i]
        bb = max(ni, 0) * A["buyback_pct_ni"][i]
        sbc = rev * A["sbc_pct"][i]
        capex = rev * A["capex_pct"][i]

        ar = rev * A["dso"][i] / 365
        inv = cogs * A["dio"][i] / 365
        ap = cogs * A["dpo"][i] / 365
        ol = a.other_liab_pct_rev * rev if a.other_liab_pct_rev is not None else prev["ol"]
        d_ar, d_inv, d_ap, d_ol = ar - prev["ar"], inv - prev["inv"], ap - prev["ap"], ol - prev["ol"]

        cfo = ni + da + sbc - d_ar - d_inv + d_ap + d_ol
        cfi = -capex
        cff = A["net_borrowing"][i] - div - bb
        d_cash = cfo + cfi + cff
        cash = prev["cash"] + d_cash
        if cash < 0:
            warn.append(f"FY{y}: cash negative ({cash:,.0f}). Adjust buybacks/dividends/borrowing.")
        ppe = prev["ppe"] + capex - da
        debt = prev["debt"] + A["net_borrowing"][i]
        eq = prev["eq"] + ni + sbc - div - bb
        shares = prev["shares"] * (1 + A["share_change"][i]) if shares0 == shares0 else np.nan

        tot_assets = cash + sti0 + ar + inv + ppe + other_assets
        tot_liab = ap + debt + lease0 + ol
        d_nwc = d_ar + d_inv - d_ap - d_ol
        nopat = ebit * (1 - A["tax_rate"][i])

        inc.append(dict(year=y, revenue=rev, growth=A["revenue_growth"][i], cogs=cogs, gross_profit=gp,
                        gross_margin=gp / rev, sga=sga, ebit=ebit, ebit_margin=ebit / rev, da=da, ebitda=ebitda,
                        interest_expense=int_exp, interest_income=int_inc, pretax_income=pretax, tax=tax,
                        net_income=ni, net_margin=ni / rev, shares=shares, eps=ni / shares if shares == shares else np.nan,
                        dividends=div, buybacks=bb, sbc=sbc))
        bal.append(dict(year=y, cash=cash, sti=sti0, receivables=ar, inventory=inv, ppe=ppe,
                        other_assets=other_assets, total_assets=tot_assets, payables=ap, debt=debt,
                        leases=lease0, other_liab=ol, total_liab=tot_liab, equity=eq,
                        total_liab_equity=tot_liab + eq, check=tot_assets - tot_liab - eq))
        cf.append(dict(year=y, net_income=ni, da=da, sbc=sbc, d_receivables=-d_ar, d_inventory=-d_inv,
                       d_payables=d_ap, d_other_liab=d_ol, cfo=cfo, capex=-capex, cfi=cfi,
                       net_borrowing=A["net_borrowing"][i], dividends=-div, buybacks=-bb, cff=cff,
                       net_change_cash=d_cash, fcf_equity=cfo - capex))
        fc.append(dict(year=y, ebit=ebit, tax_rate=A["tax_rate"][i], nopat=nopat, da=da, capex=capex,
                       d_nwc=d_nwc, fcff=nopat + da - capex - d_nwc,
                       reinvestment_rate=(capex - da + d_nwc) / nopat if nopat else np.nan))
        prev.update(rev=rev, cash=cash, ar=ar, inv=inv, ppe=ppe, ap=ap, debt=debt, ol=ol, eq=eq, shares=shares)

    res = ForecastResult(*(pd.DataFrame(x).set_index("year") for x in (inc, bal, cf, fc)), assumptions=a, warnings=warn)
    if res.max_balance_error > 1e-6:
        res.warnings.append(f"Balance sheet does not balance (max error {res.max_balance_error:,.4f}).")
    return res
