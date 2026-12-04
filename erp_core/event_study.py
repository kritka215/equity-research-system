"""
EVENT STUDY ENGINE (company-agnostic).

Implements:
- SEC 8-K Item 2.02 extraction with US/Eastern 16:00 market-close mapping.
- Market-model abnormal returns over [-250, -30] estimation window,
  excluding overlapping [-5, +5] windows of other events.
- Market-adjusted return (R_i - R_m) robustness benchmark.
- Cross-sectional t-tests and exact binomial sign tests.
- Seasonal random-walk SUE (Standardized Unexpected Earnings) using strictly prior data.
"""
from __future__ import annotations

from zoneinfo import ZoneInfo
import numpy as np
import pandas as pd
from scipy import stats

ET_TZ = ZoneInfo("America/New_York")
DEFAULT_WINDOWS = {
    "car_m1_p1": (-1, 1),
    "car_0_p1": (0, 1),
    "car_p2_p10": (2, 10),
    "car_m10_m2": (-10, -2),
}


def map_acceptance_to_day0(
    acceptance_dt: str | pd.Timestamp,
    trading_dates: pd.DatetimeIndex,
) -> tuple[pd.Timestamp | None, pd.Timestamp, bool]:
    """
    Convert SEC acceptanceDateTime (UTC) to US/Eastern.
    If at or after 16:00 ET, day 0 = next trading day; else same trading day
    (or next trading day if weekend/holiday).
    Returns (day0_timestamp, et_timestamp, after_close_bool).
    """
    ts = pd.Timestamp(acceptance_dt)
    if ts.tzinfo is None:
        ts = ts.tz_localize("UTC")
    et_ts = ts.tz_convert(ET_TZ)
    after_close = et_ts.hour >= 16
    target_date = (et_ts + pd.Timedelta(days=1)).date() if after_close else et_ts.date()
    target_ts = pd.Timestamp(target_date)

    td = pd.DatetimeIndex(trading_dates).sort_values()
    pos = td.searchsorted(target_ts, side="left")
    if pos >= len(td):
        return None, et_ts, after_close
    return td[pos], et_ts, after_close


def extract_item_202_events(
    submissions: dict,
    trading_dates: pd.DatetimeIndex,
    ticker: str,
    start_date: str | None = None,
    end_date: str | None = None,
) -> pd.DataFrame:
    """
    Extract all 8-K filings containing Item 2.02 from SEC submissions JSON
    and map acceptanceDateTime to Day 0 trading dates.
    """
    rec = submissions.get("filings", {}).get("recent", {})
    forms = rec.get("form", [])
    items = rec.get("items", [])
    acc_dts = rec.get("acceptanceDateTime", [])
    fdates = rec.get("filingDate", [])
    acc_nos = rec.get("accessionNumber", [])

    rows = []
    for i in range(len(forms)):
        if str(forms[i]).upper() != "8-K":
            continue
        item_str = str(items[i])
        if "2.02" not in item_str:
            continue
        acc_dt_str = acc_dts[i] if i < len(acc_dts) else None
        if not acc_dt_str:
            continue
        day0, et_ts, after_close = map_acceptance_to_day0(acc_dt_str, trading_dates)
        if day0 is None:
            continue
        if start_date and day0 < pd.Timestamp(start_date):
            continue
        if end_date and day0 > pd.Timestamp(end_date):
            continue
        rows.append({
            "ticker": ticker,
            "filing_date": fdates[i],
            "acceptance_utc": acc_dt_str,
            "acceptance_et": et_ts.strftime("%Y-%m-%d %H:%M:%S %Z"),
            "after_close_1600": after_close,
            "event_date": day0.strftime("%Y-%m-%d"),
            "items": item_str,
            "accession_number": acc_nos[i],
            "event_type": "earnings_8k_202",
        })

    df = pd.DataFrame(rows)
    if not df.empty:
        df = df.sort_values("event_date").drop_duplicates(subset=["ticker", "event_date"], keep="last").reset_index(drop=True)
    return df


def compute_sue(quarterly_eps: pd.DataFrame, min_prior_quarters: int = 4) -> pd.DataFrame:
    """
    Compute seasonal random-walk Standardized Unexpected Earnings (SUE):
      d_eps_t = EPS_t - EPS_{t-4}
      SUE_t   = d_eps_t / std(d_eps_{0 .. t-1})
    Strictly uses only prior observations (no look-ahead leakage).
    Expects columns: ['fiscal_year', 'fiscal_period', 'eps_diluted'] (or 'eps').
    """
    df = quarterly_eps.copy()
    eps_col = "eps_diluted" if "eps_diluted" in df.columns else "eps"
    q_map = {"Q1": 1, "Q2": 2, "Q3": 3, "Q4": 4}
    df["q_num"] = df["fiscal_period"].map(q_map)
    df = df.dropna(subset=["q_num", eps_col]).sort_values(["fiscal_year", "q_num"]).reset_index(drop=True)
    df["seasonal_diff"] = df[eps_col] - df[eps_col].shift(4)

    # Strictly prior expanding std: shift(1) ensures d_eps_t is NOT in std_prior
    df["prior_diff_std"] = (
        df["seasonal_diff"]
        .shift(1)
        .expanding(min_periods=min_prior_quarters)
        .std(ddof=1)
    )
    df["sue"] = np.where(
        df["prior_diff_std"] > 1e-8,
        df["seasonal_diff"] / df["prior_diff_std"],
        np.nan,
    )
    return df


def fiscal_quarter_end(fiscal_year: int, fiscal_period: str, fy_end_month: int = 5) -> pd.Timestamp:
    """
    Compute the exact calendar month-end date of a fiscal quarter.
    For Nike (fy_end_month=5):
      Q4 of FY2026 ends 2026-05-31; Q1=2025-08-31; Q2=2025-11-30; Q3=2026-02-28.
    """
    q_offset = {"Q1": -9, "Q2": -6, "Q3": -3, "Q4": 0}[fiscal_period]
    fy_end = pd.Timestamp(year=int(fiscal_year), month=int(fy_end_month), day=1) + pd.offsets.MonthEnd(0)
    return (fy_end + pd.DateOffset(months=q_offset)) + pd.offsets.MonthEnd(0)


def match_earnings_to_sue(
    events_df: pd.DataFrame,
    sue_df: pd.DataFrame,
    fy_end_month: int = 5,
) -> pd.DataFrame:
    """
    Match genuine quarterly earnings 8-K Item 2.02 events 1-to-1 to their fiscal
    quarter's SUE using exact fiscal quarter period_end dates.
    Distinguishes genuine quarterly earnings announcements (first pure '2.02,9.01'
    filing 15-45 days after quarter-end) from supplemental Item 2.02 filings,
    preventing duplicate matching or silent Q4 omission.
    """
    ev = events_df.copy()
    ev["filing_dt"] = pd.to_datetime(ev["filing_date"])
    ev["is_supplemental_202"] = False
    ev["matched_fiscal_year"] = pd.Series(pd.NA, index=ev.index, dtype="Int64")
    ev["matched_fiscal_period"] = pd.Series(pd.NA, index=ev.index, dtype="object")
    ev["matched_period_end"] = pd.Series(pd.NA, index=ev.index, dtype="object")
    ev["sue"] = np.nan
    ev["sue_bucket"] = pd.Series(pd.NA, index=ev.index, dtype="object")
    ev["match_status"] = "Unmatched (Outside EPS History)"

    s = sue_df.copy()
    s["period_end"] = [
        fiscal_quarter_end(int(r["fiscal_year"]), str(r["fiscal_period"]), fy_end_month)
        for _, r in s.iterrows()
    ]

    used_indices = set()
    for _, sr in s.iterrows():
        pe = sr["period_end"]
        cand = ev[
            (~ev.index.isin(used_indices))
            & (ev["filing_dt"] >= pe + pd.Timedelta(days=15))
            & (ev["filing_dt"] <= pe + pd.Timedelta(days=45))
        ].copy()
        if cand.empty:
            continue
        # Prefer pure '2.02,9.01' earnings releases over combined 5.02/7.01 filings, then earliest
        cand["is_pure_202"] = cand["items"].astype(str).str.strip().eq("2.02,9.01")
        cand = cand.sort_values(["is_pure_202", "filing_dt"], ascending=[False, True])
        best_idx = cand.index[0]
        used_indices.add(best_idx)

        ev.at[best_idx, "matched_fiscal_year"] = int(sr["fiscal_year"])
        ev.at[best_idx, "matched_fiscal_period"] = str(sr["fiscal_period"])
        ev.at[best_idx, "matched_period_end"] = pe.strftime("%Y-%m-%d")
        if pd.notna(sr["sue"]):
            val_sue = float(sr["sue"])
            ev.at[best_idx, "sue"] = val_sue
            ev.at[best_idx, "sue_bucket"] = "Positive SUE (>0)" if val_sue > 0 else "Negative SUE (<=0)"
            ev.at[best_idx, "match_status"] = "Matched (Quarterly Earnings + SUE)"
        else:
            ev.at[best_idx, "match_status"] = "Matched (Quarterly Earnings; Prior SUE < 4q)"

        # Flag any other Item 2.02 filings in the same 15-45d window as supplemental
        for other_idx in cand.index[1:]:
            if other_idx not in used_indices:
                ev.at[other_idx, "is_supplemental_202"] = True
                ev.at[other_idx, "matched_fiscal_year"] = int(sr["fiscal_year"])
                ev.at[other_idx, "matched_fiscal_period"] = str(sr["fiscal_period"])
                ev.at[other_idx, "matched_period_end"] = pe.strftime("%Y-%m-%d")
                ev.at[other_idx, "match_status"] = "Excluded (Supplemental Item 2.02)"

    return ev.drop(columns=["filing_dt"])


def run_event_study(
    stock_ret: pd.Series,
    market_ret: pd.Series,
    events_df: pd.DataFrame,
    ticker: str = "NKE",
    est_start: int = -250,
    est_end: int = -30,
    excl_halfwidth: int = 5,
    min_est_obs: int = 100,
    windows: dict[str, tuple[int, int]] | None = None,
) -> pd.DataFrame:
    """
    Run market-model & market-adjusted event study for a single security.
    - Estimation window: [est_start, est_end] relative to Day 0.
    - Excludes [-excl_halfwidth, +excl_halfwidth] around any other event in events_df.
    - Requires >= min_est_obs valid estimation days.
    """
    if windows is None:
        windows = DEFAULT_WINDOWS

    aligned = pd.concat([stock_ret, market_ret], axis=1, join="inner").dropna().sort_index()
    aligned.columns = ["s", "m"]
    dates = aligned.index
    s_arr = aligned["s"].to_numpy(dtype=float)
    m_arr = aligned["m"].to_numpy(dtype=float)

    ev_dates = pd.to_datetime(events_df["event_date"]).sort_values().tolist()
    ev_indices = []
    for d in ev_dates:
        pos = dates.searchsorted(d, side="left")
        if pos < len(dates) and dates[pos] == d:
            ev_indices.append(pos)
        else:
            ev_indices.append(None)

    # Build exclusion mask for all events' [-excl_halfwidth, +excl_halfwidth]
    valid_ev_indices = [idx for idx in ev_indices if idx is not None]

    results = []
    for row_idx, (_, ev_row) in enumerate(events_df.iterrows()):
        d = pd.Timestamp(ev_row["event_date"])
        pos = dates.searchsorted(d, side="left")
        if pos >= len(dates) or dates[pos] != d:
            continue

        # Estimation window indices
        e_lo = max(0, pos + est_start)
        e_hi = pos + est_end  # inclusive
        if e_hi <= e_lo:
            continue

        est_mask = np.zeros(len(dates), dtype=bool)
        est_mask[e_lo : e_hi + 1] = True
        # Exclude [-excl_halfwidth, +excl_halfwidth] around OTHER events
        for other_pos in valid_ev_indices:
            if other_pos == pos:
                continue
            x_lo = max(0, other_pos - excl_halfwidth)
            x_hi = min(len(dates) - 1, other_pos + excl_halfwidth)
            est_mask[x_lo : x_hi + 1] = False

        n_est = int(est_mask.sum())
        if n_est < min_est_obs:
            rec = dict(ev_row)
            rec.update({"ticker": ticker, "n_est_obs": n_est, "status": "insufficient_est_obs"})
            results.append(rec)
            continue

        y_est = s_arr[est_mask]
        x_est = m_arr[est_mask]
        X = np.column_stack([np.ones(n_est), x_est])
        coef, *_ = np.linalg.lstsq(X, y_est, rcond=None)
        alpha, beta = float(coef[0]), float(coef[1])
        resid = y_est - X @ coef
        sigma_eps = float(np.sqrt((resid @ resid) / (n_est - 2)))

        rec = dict(ev_row)
        rec.update({
            "ticker": ticker,
            "n_est_obs": n_est,
            "alpha": alpha,
            "beta": beta,
            "sigma_eps": sigma_eps,
            "status": "ok",
        })

        # Day 0 raw & abnormal return
        r_s0 = float(s_arr[pos])
        r_m0 = float(m_arr[pos])
        rec["day0_ret"] = r_s0
        rec["day0_mkt_ret"] = r_m0
        rec["day0_ar_mm"] = r_s0 - (alpha + beta * r_m0)
        rec["day0_ar_mar"] = r_s0 - r_m0

        # Pre-event [-30, -2] and post-event [+1, +30] annualized vol
        pre_lo, pre_hi = max(0, pos - 30), max(0, pos - 1)
        pst_lo, pst_hi = min(len(dates), pos + 1), min(len(dates), pos + 31)
        rec["pre_vol_30d"] = float(s_arr[pre_lo:pre_hi].std(ddof=1) * np.sqrt(252)) if (pre_hi - pre_lo) >= 10 else np.nan
        rec["post_vol_30d"] = float(s_arr[pst_lo:pst_hi].std(ddof=1) * np.sqrt(252)) if (pst_hi - pst_lo) >= 10 else np.nan

        for w_name, (w_lo, w_hi) in windows.items():
            idx_lo = pos + w_lo
            idx_hi = pos + w_hi
            if idx_lo < 0 or idx_hi >= len(dates):
                rec[w_name] = np.nan
                rec[f"{w_name}_t"] = np.nan
                rec[f"{w_name}_mar"] = np.nan
                continue
            L = idx_hi - idx_lo + 1
            rs_w = s_arr[idx_lo : idx_hi + 1]
            rm_w = m_arr[idx_lo : idx_hi + 1]
            ar_mm = rs_w - (alpha + beta * rm_w)
            ar_mar = rs_w - rm_w
            car_mm = float(ar_mm.sum())
            car_mar = float(ar_mar.sum())
            se_car = sigma_eps * np.sqrt(L)
            t_stat = float(car_mm / se_car) if se_car > 0 else np.nan
            rec[w_name] = car_mm
            rec[f"{w_name}_t"] = t_stat
            rec[f"{w_name}_mar"] = car_mar

        results.append(rec)

    return pd.DataFrame(results)


def aggregate_event_stats(
    results_df: pd.DataFrame,
    window_cols: list[str] | None = None,
    group_name: str = "All",
) -> pd.DataFrame:
    """
    Compute cross-sectional mean CAR, median CAR, cross-sectional t-stat & p-value,
    share positive, and exact two-sided binomial sign test p-value.
    """
    if window_cols is None:
        window_cols = list(DEFAULT_WINDOWS.keys())

    ok = results_df[results_df.get("status", "ok") == "ok"] if not results_df.empty else results_df
    rows = []
    for col in window_cols:
        for suffix, label in [("", "Market Model"), ("_mar", "Market-Adjusted")]:
            c = f"{col}{suffix}"
            if c not in ok.columns:
                continue
            vals = ok[c].dropna().to_numpy(dtype=float)
            n = len(vals)
            if n < 2:
                rows.append({
                    "group": group_name, "window": col, "model": label, "n": n,
                    "mean_car": float(vals.mean()) if n == 1 else np.nan,
                    "median_car": float(np.median(vals)) if n == 1 else np.nan,
                    "std_car": np.nan, "t_stat": np.nan, "p_value_t": np.nan,
                    "share_positive": float((vals > 0).mean()) if n == 1 else np.nan,
                    "sign_test_p": np.nan,
                })
                continue
            mean_v = float(vals.mean())
            std_v = float(vals.std(ddof=1))
            t_stat = float(mean_v / (std_v / np.sqrt(n))) if std_v > 0 else np.nan
            p_t = float(2.0 * stats.t.sf(abs(t_stat), df=n - 1)) if np.isfinite(t_stat) else np.nan
            n_pos = int((vals > 0).sum())
            sign_p = float(stats.binomtest(n_pos, n, p=0.5, alternative="two-sided").pvalue)
            rows.append({
                "group": group_name,
                "window": col,
                "model": label,
                "n": n,
                "mean_car": mean_v,
                "median_car": float(np.median(vals)),
                "std_car": std_v,
                "t_stat": t_stat,
                "p_value_t": p_t,
                "share_positive": float(n_pos / n),
                "sign_test_p": sign_p,
            })
    return pd.DataFrame(rows)
