"""
DCF VALUATION ENGINE: WACC, FCFF discounting with stub period + mid-year convention, three terminal
value methods, EV-to-equity bridge, sensitivity grids, scenario valuation, reverse DCF.

Key methodology points (be ready to defend these):
* FCFF discounted at WACC gives ENTERPRISE value; subtract net debt etc. to get equity value.
* Valuation date != fiscal year end. The first forecast year is only partly in the future, so its cash
  flow is pro-rated (stub) and all cash flows are discounted from the valuation date.
* Mid-year convention: explicit forecast cash flows are discounted at their
  estimated mid-period receipt dates. Terminal value is measured at the final
  forecast year-end and discounted from that horizon date.
* Terminal value is usually 60-80% of EV; always report that share and sanity-check implied multiples.
* LEASES: only subtract lease liabilities in the bridge if EBITDA/FCFF are pre-lease cost (IFRS 16).
  For US GAAP operating leases rent is already in FCFF -> do NOT also deduct the liability.
"""
from __future__ import annotations
from dataclasses import dataclass
import datetime as dt
import numpy as np
import pandas as pd
from scipy.optimize import brentq


# ----------------------------------------------------------------- WACC
@dataclass
class WACCInputs:
    risk_free: float
    beta: float
    equity_risk_premium: float
    pre_tax_cost_of_debt: float
    tax_rate: float
    market_cap: float                 # E, USD m (market value)
    debt: float                       # D, USD m (book as proxy for market value)
    size_premium: float = 0.0


def wacc(w: WACCInputs) -> dict:
    ke = w.risk_free + w.beta * w.equity_risk_premium + w.size_premium       # CAPM
    kd_at = w.pre_tax_cost_of_debt * (1 - w.tax_rate)
    V = w.market_cap + w.debt
    we, wd = w.market_cap / V, w.debt / V
    return {"cost_of_equity": float(ke), "after_tax_cost_of_debt": float(kd_at), "weight_equity": float(we),
            "weight_debt": float(wd), "wacc": float(we * ke + wd * kd_at)}


# ----------------------------------------------------------------- timing
def fy_end_date(fiscal_label: int, fy_end_month: int, label_offset: int = 0) -> pd.Timestamp:
    """
    Month-end of fiscal year `fiscal_label`. Nike FY2027 ends 31 May 2027 -> (2027, month=5, offset=0).
    Companies that label years by START year (e.g. FY2025 ending Feb 2026) use label_offset=+1.
    """
    return pd.Timestamp(year=fiscal_label + label_offset, month=fy_end_month, day=1) + pd.offsets.MonthEnd(0)


def _schedule(years, fy_end_month, label_offset, valuation_date, mid_year):
    val = pd.Timestamp(valuation_date)
    rows = []
    for y in years:
        end = fy_end_date(y, fy_end_month, label_offset)
        start = fy_end_date(y - 1, fy_end_month, label_offset)
        length = (end - start).days
        remaining = (end - max(val, start)).days
        frac = float(np.clip(remaining / length, 0, 1))
        t_end = (end - val).days / 365.25
        t_cf = t_end - (0.5 * frac * length / 365.25 if mid_year else 0.0)
        rows.append(dict(year=y, period_end=end, fraction=frac, t_end=t_end, t_cashflow=max(t_cf, 0.0)))
    return pd.DataFrame(rows).set_index("year")


# ----------------------------------------------------------------- core valuation
def value_dcf(fcff: pd.Series, wacc_rate: float, terminal_growth: float, valuation_date,
              fy_end_month: int, net_debt: float, shares_m: float, label_offset: int = 0,
              mid_year: bool = True, terminal_method: str = "gordon",
              terminal_ebitda: float | None = None, exit_multiple: float | None = None,
              terminal_nopat: float | None = None, ronic: float | None = None,
              minority: float = 0.0, preferred: float = 0.0, other_nonop_assets: float = 0.0) -> dict:
    """
    terminal_method:
      'gordon'        TV = FCFF_N x (1+g)/(WACC-g)
      'value_driver'  TV = NOPAT_N x (1+g) x (1 - g/RONIC)/(WACC-g)   (ties reinvestment to growth; preferred)
      'exit_multiple' TV = EBITDA_N x multiple
    `net_debt` should come from the LATEST balance sheet (latest quarter), not necessarily the last FY.
    """
    if terminal_method != "exit_multiple" and terminal_growth >= wacc_rate:
        raise ValueError(f"terminal growth {terminal_growth:.2%} must be below WACC {wacc_rate:.2%}")
    sch = _schedule(list(fcff.index), fy_end_month, label_offset, valuation_date, mid_year)
    sch["fcff"] = fcff.values
    sch["cash_flow_counted"] = sch["fcff"] * sch["fraction"]
    sch["discount_factor"] = 1 / (1 + wacc_rate) ** sch["t_cashflow"]
    sch["pv"] = sch["cash_flow_counted"] * sch["discount_factor"]
    N = sch.index[-1]
    if terminal_method == "gordon":
        tv = sch.loc[N, "fcff"] * (1 + terminal_growth) / (wacc_rate - terminal_growth)
        t_tv = sch.loc[N, "t_end"]            # consistent with mid-year flows (perpetuity of mid-year flows)
    elif terminal_method == "value_driver":
        if terminal_nopat is None or ronic is None:
            raise ValueError("value_driver needs terminal_nopat and ronic")
        tv = terminal_nopat * (1 + terminal_growth) * (1 - terminal_growth / ronic) / (wacc_rate - terminal_growth)
        t_tv = sch.loc[N, "t_end"]
    elif terminal_method == "exit_multiple":
        if terminal_ebitda is None or exit_multiple is None:
            raise ValueError("exit_multiple needs terminal_ebitda and exit_multiple")
        tv = terminal_ebitda * exit_multiple
        t_tv = sch.loc[N, "t_end"]                  # multiples are quoted at the horizon date
    else:
        raise ValueError(terminal_method)
    pv_tv = tv / (1 + wacc_rate) ** t_tv
    pv_fcff = float(sch["pv"].sum())
    ev = pv_fcff + pv_tv
    equity = ev - net_debt - minority - preferred + other_nonop_assets
    per_share = equity / shares_m
    out = {"enterprise_value": ev, "pv_fcff": pv_fcff, "pv_terminal": float(pv_tv),
           "terminal_value_share": float(pv_tv / ev), "equity_value": equity, "value_per_share": per_share,
           "terminal_value_undiscounted": float(tv), "schedule": sch, "wacc": wacc_rate,
           "terminal_growth": terminal_growth, "terminal_method": terminal_method}
    if terminal_method != "exit_multiple" and terminal_ebitda:
        out["implied_exit_ev_ebitda"] = float(tv / terminal_ebitda)
    if terminal_method == "exit_multiple":
        # growth implied by the exit multiple, from TV = FCFF_N(1+g)/(WACC-g)
        f = sch.loc[N, "fcff"]
        out["implied_perpetual_growth"] = float((tv * wacc_rate - f) / (tv + f))
    return out


def dcf_from_forecast(fr, wacc_rate: float, terminal_growth: float, valuation_date, fy_end_month: int,
                      net_debt: float, shares_m: float, **kw) -> dict:
    """Convenience wrapper that pulls FCFF / EBITDA / NOPAT out of a ForecastResult."""
    kw.setdefault("terminal_ebitda", float(fr.income["ebitda"].iloc[-1]))
    kw.setdefault("terminal_nopat", float(fr.fcff["nopat"].iloc[-1]))
    return value_dcf(fr.fcff["fcff"], wacc_rate, terminal_growth, valuation_date, fy_end_month,
                     net_debt, shares_m, **kw)


# ----------------------------------------------------------------- sensitivity
def sensitivity_wacc_growth(fcff: pd.Series, base_wacc: float, base_g: float, step_w: float = 0.005,
                            step_g: float = 0.005, n: int = 2, **kw) -> pd.DataFrame:
    """Value per share on a (WACC rows) x (terminal growth columns) grid. kw = value_dcf args."""
    waccs = [round(base_wacc + k * step_w, 6) for k in range(-n, n + 1)]
    gs = [round(base_g + k * step_g, 6) for k in range(-n, n + 1)]
    grid = pd.DataFrame(index=pd.Index(waccs, name="WACC"), columns=pd.Index(gs, name="terminal_g"), dtype=float)
    for w in waccs:
        for g in gs:
            try:
                grid.loc[w, g] = value_dcf(fcff, w, g, **kw)["value_per_share"]
            except ValueError:
                grid.loc[w, g] = np.nan
    return grid


def sensitivity_wacc_multiple(fcff: pd.Series, base_wacc: float, base_multiple: float, terminal_ebitda: float,
                              step_w: float = 0.005, step_m: float = 1.0, n: int = 2, **kw) -> pd.DataFrame:
    waccs = [round(base_wacc + k * step_w, 6) for k in range(-n, n + 1)]
    ms = [base_multiple + k * step_m for k in range(-n, n + 1)]
    grid = pd.DataFrame(index=pd.Index(waccs, name="WACC"), columns=pd.Index(ms, name="exit_EV/EBITDA"), dtype=float)
    for w in waccs:
        for m in ms:
            grid.loc[w, m] = value_dcf(fcff, w, 0.0, terminal_method="exit_multiple",
                                       terminal_ebitda=terminal_ebitda, exit_multiple=m, **kw)["value_per_share"]
    return grid


# ----------------------------------------------------------------- scenarios
def scenario_valuation(results: dict, probabilities: dict, wacc_rate: float, terminal_growth: float,
                       valuation_date, fy_end_month: int, net_debt: float, shares_m: float, **kw) -> pd.DataFrame:
    """results: {'bear': ForecastResult, ...}. Returns per-scenario value and the probability-weighted value."""
    if abs(sum(probabilities.values()) - 1) > 1e-9:
        raise ValueError("scenario probabilities must sum to 1")
    rows = {}
    for name, fr in results.items():
        v = dcf_from_forecast(fr, wacc_rate, terminal_growth, valuation_date, fy_end_month, net_debt, shares_m, **kw)
        rows[name] = {"value_per_share": v["value_per_share"], "enterprise_value": v["enterprise_value"],
                      "tv_share": v["terminal_value_share"], "probability": probabilities[name],
                      "fy_last_ebit_margin": fr.income["ebit_margin"].iloc[-1]}
    df = pd.DataFrame(rows).T
    df.loc["probability_weighted", "value_per_share"] = float((df["value_per_share"] * df["probability"]).sum())
    return df


# ----------------------------------------------------------------- reverse DCF
def implied_terminal_growth(target_price: float, fcff: pd.Series, wacc_rate: float, **kw) -> float | None:
    """Terminal growth rate that makes DCF value per share equal the market price (Gordon method)."""
    f = lambda g: value_dcf(fcff, wacc_rate, g, terminal_method="gordon", **kw)["value_per_share"] - target_price
    lo, hi = -0.05, wacc_rate - 1e-4
    if f(lo) * f(hi) > 0:
        return None
    return float(brentq(f, lo, hi))


def implied_wacc(target_price: float, fcff: pd.Series, terminal_growth: float, **kw) -> float | None:
    f = lambda w: value_dcf(fcff, w, terminal_growth, terminal_method="gordon", **kw)["value_per_share"] - target_price
    lo, hi = terminal_growth + 0.005, 0.25
    if f(lo) * f(hi) > 0:
        return None
    return float(brentq(f, lo, hi))
