"""
COMPARABLE COMPANY (TRADING MULTIPLES) VALUATION.

Peer table contract (USD m, TTM flows, latest balance sheet), one row per ticker:
  ticker, market_cap, total_debt, cash, minority, revenue_ttm, ebitda_ttm, ebit_ttm,
  net_income_ttm, book_equity, revenue_growth, ebitda_margin
Rules that keep multiples honest:
  * EV = market cap + debt - cash + minority. Debt definition must match the EBITDA definition
    (US GAAP operating leases: exclude lease liabilities; IFRS 16: include them).
  * Negative or zero denominators give NaN multiples (a negative P/E is not a multiple).
  * Use median / quartiles, not mean, because peer sets are tiny and outliers dominate.
  * Different fiscal year-ends make TTM the only fair basis.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

MULTIPLES = {
    "ev_sales": ("ev", "revenue_ttm"),
    "ev_ebitda": ("ev", "ebitda_ttm"),
    "ev_ebit": ("ev", "ebit_ttm"),
    "pe": ("market_cap", "net_income_ttm"),
    "pb": ("market_cap", "book_equity"),
}


def compute_multiples(peers: pd.DataFrame) -> pd.DataFrame:
    p = peers.copy().set_index("ticker") if "ticker" in peers.columns else peers.copy()
    for c in ("minority",):
        if c not in p:
            p[c] = 0.0
    p["ev"] = p["market_cap"] + p["total_debt"] - p["cash"] + p["minority"].fillna(0)
    for name, (num, den) in MULTIPLES.items():
        if den in p:
            p[name] = p[num] / p[den].where(p[den] > 0)
    return p


def multiple_stats(p: pd.DataFrame, cols=tuple(MULTIPLES)) -> pd.DataFrame:
    rows = {}
    for c in cols:
        if c in p:
            s = p[c].replace([np.inf, -np.inf], np.nan).dropna()
            rows[c] = {"n": len(s), "min": s.min(), "q1": s.quantile(.25), "median": s.median(),
                       "mean": s.mean(), "q3": s.quantile(.75), "max": s.max()} if len(s) else {"n": 0}
    return pd.DataFrame(rows).T


def implied_valuation(target: dict, stats: pd.DataFrame, net_debt: float, shares_m: float,
                      minority: float = 0.0, use=("ev_ebitda", "ev_sales", "pe")) -> pd.DataFrame:
    """
    Apply peer q1 / median / q3 multiples to the TARGET's own TTM metrics.
    target keys: revenue_ttm, ebitda_ttm, ebit_ttm, net_income_ttm, book_equity.
    EV multiples -> EV -> minus net debt -> equity -> per share.  P/E and P/B -> equity directly.
    """
    metric = {"ev_sales": "revenue_ttm", "ev_ebitda": "ebitda_ttm", "ev_ebit": "ebit_ttm",
              "pe": "net_income_ttm", "pb": "book_equity"}
    out = {}
    for m in use:
        if m not in stats.index or stats.loc[m].get("n", 0) < 2 or m not in metric:
            continue
        row = {}
        for label in ("q1", "median", "q3"):
            mult, base = stats.loc[m, label], target[metric[m]]
            equity = (mult * base - net_debt - minority) if m.startswith("ev_") else mult * base
            row[label] = equity / shares_m
        out[m] = row
    return pd.DataFrame(out).T.rename(columns={"q1": "low (q1)", "median": "mid (median)", "q3": "high (q3)"})


def football_field(implied: pd.DataFrame, dcf_range: tuple[float, float] | None = None,
                   price: float | None = None) -> pd.DataFrame:
    """Table feeding a 'football field' chart (plot with Plotly in the dashboard)."""
    ff = implied.copy()
    if dcf_range:
        ff.loc["dcf (scenario range)"] = [dcf_range[0], np.mean(dcf_range), dcf_range[1]]
    if price is not None:
        ff["current_price"] = price
    return ff


def peer_row_from_fundamentals(ticker: str, ttm: dict, market: dict, net_debt_inputs: dict) -> dict:
    """
    Build one peer row from YOUR pipeline (preferred: same definitions as the target).
    ttm: revenue, ebitda, ebit, net_income  (TTM, USD m)   market: price, shares_m
    net_debt_inputs: total_debt, cash (incl. short-term investments), book_equity, minority
    """
    mcap = market["price"] * market["shares_m"]
    return dict(ticker=ticker, market_cap=mcap, total_debt=net_debt_inputs["total_debt"],
                cash=net_debt_inputs["cash"], minority=net_debt_inputs.get("minority", 0.0),
                revenue_ttm=ttm["revenue"], ebitda_ttm=ttm["ebitda"], ebit_ttm=ttm["ebit"],
                net_income_ttm=ttm["net_income"], book_equity=net_debt_inputs["book_equity"])


def fetch_peer_snapshot_yfinance(tickers: list[str]) -> pd.DataFrame:
    """
    QUICK-START ONLY. yfinance snapshots are not point-in-time, mix definitions across companies, and
    `totalDebt` usually INCLUDES lease liabilities while EBITDA is post-rent (a US GAAP inconsistency that
    inflates EV/EBITDA). Prefer peer_row_from_fundamentals() fed by your own SEC pipeline.
    """
    import yfinance as yf
    rows = []
    for t in tickers:
        i = yf.Ticker(t).info or {}
        rows.append(dict(ticker=t, market_cap=(i.get("marketCap") or np.nan) / 1e6,
                         total_debt=(i.get("totalDebt") or 0) / 1e6, cash=(i.get("totalCash") or 0) / 1e6,
                         revenue_ttm=(i.get("totalRevenue") or np.nan) / 1e6,
                         ebitda_ttm=(i.get("ebitda") or np.nan) / 1e6,
                         net_income_ttm=(i.get("netIncomeToCommon") or np.nan) / 1e6,
                         book_equity=(i.get("bookValue") or np.nan) * (i.get("sharesOutstanding") or np.nan) / 1e6,
                         revenue_growth=i.get("revenueGrowth"), ebitda_margin=i.get("ebitdaMargins")))
    return pd.DataFrame(rows)
