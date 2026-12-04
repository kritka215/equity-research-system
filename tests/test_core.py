"""Test suite for erp_core and Phase 2 forecasting engine.

Run: python -m pytest -v   OR   python tests/test_core.py

Tests are grouped:
  CORE (8) - erp_core unit tests for forecast, DCF, WACC, beta, comps, TTM
  PHASE 2 (5) - integration tests for the Phase 2 three-statement forecasting engine
"""
import sys, pathlib
ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np, pandas as pd
from erp_core.synthetic import make_synthetic_company, make_synthetic_peers
from erp_core.schema import finalize
from erp_core import performance as perf, forecast as fc, dcf, comps, market_data as md


def _hist():
    return finalize(make_synthetic_company(), verbose=False)


def test_forecast_balances_in_every_scenario():
    h = _hist()
    for a in fc.default_scenarios(fc.derive_default_assumptions(h)).values():
        assert fc.run_forecast(h, a).max_balance_error < 1e-6


def test_cash_flow_ties_to_balance_sheet_cash():
    h = _hist(); r = fc.run_forecast(h, fc.derive_default_assumptions(h))
    d_cash = r.balance["cash"].diff().dropna()
    assert np.allclose(d_cash.values, r.cashflow["net_change_cash"].values)


def test_wacc_hand_calc():
    w = dcf.wacc(dcf.WACCInputs(0.04, 1.2, 0.05, 0.06, 0.25, 800, 200))
    assert abs(w["cost_of_equity"] - 0.10) < 1e-12
    assert abs(w["wacc"] - (0.8 * 0.10 + 0.2 * 0.045)) < 1e-12


def test_dcf_matches_closed_form_perpetuity():
    # flat FCFF 100, valued exactly at the base fiscal year end, end-of-year discounting
    f = pd.Series([100.0] * 5, index=range(2027, 2032))
    w, g = 0.09, 0.02
    v = dcf.value_dcf(f, w, g, valuation_date="2026-05-31", fy_end_month=5, net_debt=0, shares_m=1,
                      mid_year=False)
    expected = sum(100 / (1 + w) ** t for t in range(1, 6)) + 100 * (1 + g) / (w - g) / (1 + w) ** 5
    assert abs(v["value_per_share"] / expected - 1) < 0.004     # day-count (365.25) tolerance


def test_reverse_dcf_recovers_growth():
    f = pd.Series([100.0, 105, 110, 115, 120], index=range(2027, 2032))
    kw = dict(valuation_date="2026-05-31", fy_end_month=5, net_debt=500, shares_m=10)
    price = dcf.value_dcf(f, 0.09, 0.025, **kw)["value_per_share"]
    assert abs(dcf.implied_terminal_growth(price, f, 0.09, **kw) - 0.025) < 1e-6


def test_comps_implied_value_and_negative_pe_excluded():
    pm = comps.compute_multiples(make_synthetic_peers())
    assert np.isnan(pm.loc["P3", "pe"])                 # negative earnings -> no P/E
    st = comps.multiple_stats(pm)
    assert st.loc["ev_ebitda", "n"] == 5
    imp = comps.implied_valuation(dict(revenue_ttm=100, ebitda_ttm=20, ebit_ttm=15, net_income_ttm=10, book_equity=50),
                                  st, net_debt=10, shares_m=5, use=("ev_ebitda",))
    m = st.loc["ev_ebitda", "median"]
    assert abs(imp.loc["ev_ebitda", "mid (median)"] - (m * 20 - 10) / 5) < 1e-9


def test_beta_recovers_known_slope():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2020-01-03", periods=300, freq="W-FRI")
    m = pd.Series(rng.normal(0.002, 0.02, 300), index=idx)
    s = 1.3 * m + pd.Series(rng.normal(0, 0.005, 300), index=idx)
    assert abs(md.estimate_beta(s, m)["beta_raw"] - 1.3) < 0.05


def test_ttm_requires_consecutive_quarters():
    q = pd.DataFrame({"fiscal_year": [2025]*3 + [2026]*3, "fiscal_quarter": [1, 2, 4, 1, 2, 3], "rev": [10]*6})
    out = perf.ttm(q, ["rev"], [])
    # FY25Q3 is missing: windows spanning the gap must be NaN; only FY25Q4..FY26Q3 is truly consecutive
    assert out["rev"].iloc[:5].isna().all() and out["rev"].iloc[5] == 40



# ═══════════════════════════════════════════════════════════════════
# PHASE 2 INTEGRATION TESTS — Three-Statement Forecasting Engine
# These tests use the Nike scenario drivers defined in build_forecast.py.
# They test mathematical properties, not specific Nike values, to remain
# company-agnostic and avoid hardcoding outputs that may legitimately change.
# ═══════════════════════════════════════════════════════════════════

def _nke_scenarios():
    """Return Base/Bear/Bull ForecastResult objects using Nike assumptions."""
    import sys
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(root))
    from erp_core.adapters import get_statement
    from src.forecasting.build_forecast import SCENARIO_DRIVERS
    hist = get_statement("NKE", "annual", basis="latest", root=root)
    return {name: fc.run_forecast(hist, asm) for name, asm in SCENARIO_DRIVERS.items()}


def test_phase2_balance_sheet_balances_nke():
    """Balance sheet identity Assets = Liabilities + Equity holds in every Nike scenario and year."""
    results = _nke_scenarios()
    for name, res in results.items():
        err = res.max_balance_error
        assert err < 1e-5, f"{name} balance error {err:.2e} exceeds tolerance"


def test_phase2_cash_flow_ties_to_balance_sheet_cash_nke():
    """Net change in cash in CFS matches the period change in balance sheet cash for all Nike scenarios."""
    results = _nke_scenarios()
    for name, res in results.items():
        d_cash = res.balance["cash"].diff().dropna()
        assert np.allclose(d_cash.values, res.cashflow["net_change_cash"].values, atol=1e-6), \
            f"{name} CFS-to-BS cash mismatch"


def test_phase2_bear_less_than_base_less_than_bull_revenue():
    """Bear < Base < Bull in every forecast year for revenue (monotonicity check)."""
    results = _nke_scenarios()
    bear_rev = results["Bear"].income["revenue"]
    base_rev = results["Base"].income["revenue"]
    bull_rev = results["Bull"].income["revenue"]
    assert (bear_rev < base_rev).all(), "Bear revenue should be strictly below Base in all years"
    assert (base_rev < bull_rev).all(), "Base revenue should be strictly below Bull in all years"


def test_phase2_fcff_positive_in_base_case():
    """FCFF must be positive in the Base case in all forecast years (viable operating model)."""
    results = _nke_scenarios()
    assert (results["Base"].fcff["fcff"] > 0).all(), \
        "Base case FCFF should be positive in all years"


def test_phase2_equity_builds_correctly_nke():
    """
    Equity identity: equity[t] = equity[t-1] + net_income - dividends - buybacks + sbc.
    Test holds for all Nike scenarios (validates the closed-loop equity roll).
    """
    results = _nke_scenarios()
    for name, res in results.items():
        bs = res.balance
        inc = res.income
        cf = res.cashflow
        for i in range(1, len(bs)):
            yr = bs.index[i]
            prev_yr = bs.index[i - 1]
            ni    = float(inc.loc[yr, "net_income"])
            sbc   = float(inc.loc[yr, "sbc"])
            div   = abs(float(cf.loc[yr, "dividends"]))
            bb    = abs(float(cf.loc[yr, "buybacks"]))
            eq_start = float(bs.loc[prev_yr, "equity"])
            eq_end   = float(bs.loc[yr, "equity"])
            expected = eq_start + ni + sbc - div - bb
            assert abs(eq_end - expected) < 1e-4, \
                f"{name} FY{yr}: equity roll error {eq_end - expected:.4f}"


if __name__ == "__main__":
    fns = [v for k, v in dict(globals()).items() if k.startswith("test_")]
    for f in fns:
        f(); print("PASS", f.__name__)
    print(f"{len(fns)} passed")


def test_gordon_terminal_value_discounted_at_forecast_year_end():
    import numpy as np
    import pandas as pd
    from erp_core.dcf import value_dcf

    fcff = pd.Series(
        [100.0, 110.0, 120.0, 130.0, 140.0],
        index=[2027, 2028, 2029, 2030, 2031],
    )

    wacc = 0.0879
    terminal_growth = 0.025

    result = value_dcf(
        fcff=fcff,
        wacc_rate=wacc,
        terminal_growth=terminal_growth,
        valuation_date="2026-11-20",
        fy_end_month=5,
        net_debt=0.0,
        shares_m=100.0,
        terminal_method="gordon",
        mid_year=True,
    )

    schedule = result["schedule"]
    final_year = fcff.index[-1]

    expected_terminal_value = (
        fcff.iloc[-1] * (1 + terminal_growth)
        / (wacc - terminal_growth)
    )

    year_end_time = schedule.loc[final_year, "t_end"]
    mid_year_time = schedule.loc[final_year, "t_cashflow"]

    expected_pv_terminal = (
        expected_terminal_value / (1 + wacc) ** year_end_time
    )

    assert year_end_time > mid_year_time
    assert np.isclose(
        result["terminal_value_undiscounted"],
        expected_terminal_value,
    )
    assert np.isclose(
        result["pv_terminal"],
        expected_pv_terminal,
    )


# ═══════════════════════════════════════════════════════════════════
# PHASE 3 TESTS — Market Intelligence, Event Study, Macro
# ═══════════════════════════════════════════════════════════════════

def test_phase3_event_study_recovers_injected_5pct_abnormal_return():
    """1) Injected +5% abnormal return on a synthetic series is recovered by the event study."""
    from erp_core import event_study as es
    idx = pd.bdate_range("2022-01-03", periods=320)
    rng = np.random.default_rng(42)
    m = pd.Series(rng.normal(0.0004, 0.01, len(idx)), index=idx)
    s = 0.0001 + 1.1 * m
    ev_day = idx[270]
    s.loc[ev_day] += 0.05  # inject exact +5% abnormal return on Day 0
    ev_df = pd.DataFrame([{"event_date": ev_day.strftime("%Y-%m-%d"), "event_type": "synthetic"}])
    res = es.run_event_study(s, m, ev_df, ticker="SYN")
    assert len(res) == 1 and res["status"].iloc[0] == "ok"
    assert abs(res["day0_ar_mm"].iloc[0] - 0.05) < 1e-10
    assert abs(res["car_m1_p1"].iloc[0] - 0.05) < 1e-10


def test_phase3_after_close_maps_next_trading_day():
    """2) After-close ET (>=16:00) maps to next trading day; pre-market maps to same day."""
    from erp_core import event_study as es
    td = pd.bdate_range("2026-09-28", "2026-10-06")
    # 2026-10-01 20:15:15 UTC = 16:15:15 EDT -> next trading day 2026-10-02
    d0_after, _, after_flag = es.map_acceptance_to_day0("2026-10-01T20:15:15.000Z", td)
    assert after_flag is True and d0_after == pd.Timestamp("2026-10-02")
    # 2026-10-01 12:30:00 UTC = 08:30:00 EDT -> same trading day 2026-10-01
    d0_pre, _, pre_flag = es.map_acceptance_to_day0("2026-10-01T12:30:00.000Z", td)
    assert pre_flag is False and d0_pre == pd.Timestamp("2026-10-01")


def test_phase3_estimation_window_ends_before_event_window():
    """3) Estimation window [-250, -30] ends strictly before event window [-10, -2] (no leakage)."""
    from erp_core import event_study as es
    idx = pd.bdate_range("2022-01-03", periods=320)
    m = pd.Series(0.001, index=idx)
    s = 1.0 * m
    ev_day = idx[270]
    # Corrupt returns inside [-29, +10] — if estimation leaks into event window, alpha/beta will distort
    s.iloc[241:281] = 0.25
    s.loc[ev_day] = 0.011  # true AR = 0.011 - 0.001 = 0.010 if clean est window [-250, -30] used
    ev_df = pd.DataFrame([{"event_date": ev_day.strftime("%Y-%m-%d"), "event_type": "leak_check"}])
    res = es.run_event_study(s, m, ev_df, ticker="SYN", est_start=-250, est_end=-30)
    assert abs(res["day0_ar_mm"].iloc[0] - 0.010) < 1e-10


def test_phase3_drawdown_table_hand_built_series():
    """4) Drawdown table matches a hand-built series (peak, trough, recovery, depth)."""
    from erp_core import market_intel as mi
    dates = pd.date_range("2024-01-01", periods=6, freq="D")
    # Peak 100 (day 0) -> Trough 80 (day 2, -20%) -> Recovery 105 (day 4) -> Unrecovered 94.5 (day 5, -10%)
    px = pd.Series([100.0, 90.0, 80.0, 95.0, 105.0, 94.5], index=dates)
    dd = mi.drawdown_table(px, is_return=False, top_n=5)
    assert len(dd) == 2
    r1 = dd.iloc[0]
    assert r1["peak_date"] == dates[0] and r1["trough_date"] == dates[2] and r1["recovery_date"] == dates[4]
    assert abs(r1["depth"] - (-0.20)) < 1e-12 and r1["recovered"] == True
    r2 = dd.iloc[1]
    assert r2["peak_date"] == dates[4] and r2["trough_date"] == dates[5] and pd.isna(r2["recovery_date"])
    assert abs(r2["depth"] - (-0.10)) < 1e-12 and r2["recovered"] == False


def test_phase3_sortino_downside_deviation_hand_calc():
    """5) Sortino / downside deviation matches a hand calculation over ALL observations."""
    from erp_core import market_intel as mi
    idx = pd.date_range("2024-01-01", periods=4, freq="D")
    r = pd.Series([0.02, -0.02, 0.03, -0.04], index=idx)
    # MAR = 0.0 -> downside parts: [0, -0.02, 0, -0.04]
    # sqrt((0 + 0.0004 + 0 + 0.0016) / 4) * sqrt(252) = sqrt(0.0005) * sqrt(252)
    expected_dd = np.sqrt(0.0005) * np.sqrt(252)
    got_dd = mi.downside_deviation(r, mar=0.0, periods_per_year=252)
    assert abs(got_dd - expected_dd) < 1e-12
    rm = mi.risk_metrics(r, rf_series=0.0, periods_per_year=252)
    expected_sortino = (r.mean() * 252) / expected_dd
    assert abs(rm["sortino"] - expected_sortino) < 1e-12


def test_phase3_beta_matches_phase1_exact():
    """6) Phase 3 beta equals the Phase 1 beta stored in run_metadata.json."""
    import json, yaml
    cfg = yaml.safe_load((ROOT / "config" / "NKE.yaml").read_text(encoding="utf-8"))
    as_of = cfg["as_of"]
    p_nke = md.get_prices("NKE", start=cfg["history_start"], end="2026-11-21", cache_dir=ROOT / "data/raw/prices", max_age_days=30)
    p_mkt = md.get_prices("^GSPC", start=cfg["history_start"], end="2026-11-21", cache_dir=ROOT / "data/raw/prices", max_age_days=30)
    p_nke = p_nke[(p_nke.index <= as_of) & (p_nke.index >= cfg["market"]["beta_start"])]
    p_mkt = p_mkt[(p_mkt.index <= as_of) & (p_mkt.index >= cfg["market"]["beta_start"])]
    b = md.estimate_beta(md.to_returns(p_nke, freq="W"), md.to_returns(p_mkt, freq="W"), years=5)
    meta = json.loads((ROOT / "data/processed/nke/run_metadata.json").read_text(encoding="utf-8"))
    assert abs(b["beta_raw"] - meta["market_inputs"]["beta_stats"]["beta_raw"]) < 1e-6
    assert abs(b["beta_blume"] - meta["market_inputs"]["beta_stats"]["beta_blume"]) < 1e-6


def test_phase3_sue_uses_only_prior_data():
    """7) SUE at quarter t depends strictly on data up to t-1 (perturbing t+1 does not change SUE_t)."""
    from erp_core import event_study as es
    rows = []
    eps_vals = [1.0, 1.1, 1.2, 1.3, 1.1, 1.25, 1.35, 1.5, 1.4, 1.6, 1.5, 1.8]
    for i, val in enumerate(eps_vals):
        rows.append({"fiscal_year": 2020 + i // 4, "fiscal_period": f"Q{(i % 4) + 1}", "eps_diluted": val})
    df1 = pd.DataFrame(rows)
    df2 = df1.copy()
    df2.loc[11, "eps_diluted"] = 99.0  # extreme shock in final quarter
    s1 = es.compute_sue(df1, min_prior_quarters=4)
    s2 = es.compute_sue(df2, min_prior_quarters=4)
    # All SUE values prior to index 11 must be bit-for-bit identical
    assert np.allclose(s1["sue"].iloc[:11].dropna(), s2["sue"].iloc[:11].dropna(), atol=1e-12)


def test_phase3_time_varying_rf_sharpe_differs_from_constant_rf():
    """8) Time-varying rf Sharpe differs from constant-rf Sharpe as expected on synthetic data."""
    from erp_core import market_intel as mi
    idx = pd.bdate_range("2020-01-01", periods=500)
    rng = np.random.default_rng(7)
    r = pd.Series(rng.normal(0.0005, 0.01, len(idx)), index=idx)
    # Time-varying rf averaging ~1% annual vs constant 5% annual -> time-varying Sharpe must be higher
    rf_tv = pd.Series((1.01 ** (1 / 252) - 1.0), index=idx)
    rm_tv = mi.risk_metrics(r, rf_series=rf_tv, periods_per_year=252)
    rm_const = mi.risk_metrics(r, rf_series=0.05, periods_per_year=252)
    assert rm_tv["sharpe"] > rm_const["sharpe"]


def test_phase3_macro_frequency_alignment_daily_to_monthly():
    """9) Macro frequency alignment converts daily series to month-end changes and shifts pub lag."""
    from erp_core import macro as mc
    idx = pd.date_range("2024-01-01", "2024-04-30", freq="B")
    s = pd.Series(np.linspace(100.0, 103.0, len(idx)), index=idx, name="TEST")
    m0 = mc.align_and_transform_macro(s, transform="diff", pub_lag_months=0)
    m1 = mc.align_and_transform_macro(s, transform="diff", pub_lag_months=1)
    assert m0.index.is_month_end.all()
    assert len(m0) == 3  # Feb, Mar, Apr diffs
    assert len(m1) == 2  # shifted by 1 month
    assert abs(m1.iloc[0] - m0.iloc[0]) < 1e-12
    assert m1.index[0] == m0.index[1]


def test_phase3_overlapping_event_exclusion():
    """10) Another event's [-5, +5] window is excluded from the [-250, -30] estimation sample."""
    from erp_core import event_study as es
    idx = pd.bdate_range("2022-01-03", periods=320)
    m = pd.Series(0.001, index=idx)
    s = 1.0 * m
    other_ev = idx[120]
    target_ev = idx[270]
    # Put a massive +50% spike on other_ev inside target's [-250, -30] window
    s.loc[other_ev] += 0.50
    ev_df = pd.DataFrame([
        {"event_date": other_ev.strftime("%Y-%m-%d"), "event_type": "other"},
        {"event_date": target_ev.strftime("%Y-%m-%d"), "event_type": "target"},
    ])
    res = es.run_event_study(s, m, ev_df, ticker="SYN", est_start=-250, est_end=-30, excl_halfwidth=5)
    t_row = res[res["event_type"] == "target"].iloc[0]
    # 221 days in [-250, -30] minus 11 days in other_ev's [-5, +5] = 210 estimation obs; AR on target = 0
    assert t_row["n_est_obs"] == 210
    assert abs(t_row["day0_ar_mm"]) < 1e-10


def test_phase3_min_estimation_obs_threshold():
    """11) Event with < 100 estimation observations is flagged insufficient_est_obs."""
    from erp_core import event_study as es
    idx = pd.bdate_range("2024-01-01", periods=130)
    m = pd.Series(0.001, index=idx)
    s = 1.0 * m
    ev_day = idx[80]  # only 51 obs in [0, 50] = [-80, -30] (< 100)
    ev_df = pd.DataFrame([{"event_date": ev_day.strftime("%Y-%m-%d"), "event_type": "short"}])
    res = es.run_event_study(s, m, ev_df, ticker="SYN", min_est_obs=100)
    assert res.iloc[0]["status"] == "insufficient_est_obs"
    assert res.iloc[0]["n_est_obs"] < 100


def test_phase3_drawdown_table_from_returns():
    """12) drawdown_table(is_return=True) reproduces exact peak, trough, recovery, and depth."""
    from erp_core import market_intel as mi
    dates = pd.date_range("2024-01-01", periods=5, freq="D")
    # Wealth: 1.0 -> 1.10 -> 0.88 (-20% from 1.10) -> 0.99 -> 1.155 (recovered)
    rets = pd.Series([0.10, -0.20, 0.125, 1.155 / 0.99 - 1.0], index=dates[1:])
    dd = mi.drawdown_table(rets, is_return=True, top_n=5)
    assert len(dd) == 1
    assert abs(dd.iloc[0]["depth"] - (-0.20)) < 1e-12
    assert dd.iloc[0]["peak_date"] == dates[1]
    assert dd.iloc[0]["trough_date"] == dates[2]
    assert dd.iloc[0]["recovery_date"] == dates[4]


def test_phase3_q4_sue_matching_and_supplemental_exclusion():
    """13) Q4 SUE maps 1-to-1 to pure 2.02,9.01 release and excludes supplemental 2.02 without duplication."""
    from erp_core import event_study as es
    ev_df = pd.DataFrame([
        {"filing_date": "2026-06-23", "event_date": "2026-06-24", "items": "2.02,5.02,7.01,9.01", "accession_number": "A1"},
        {"filing_date": "2026-06-30", "event_date": "2026-07-01", "items": "2.02,9.01", "accession_number": "A2"},
    ])
    sue_df = pd.DataFrame([{"fiscal_year": 2026, "fiscal_period": "Q4", "sue": 1.25}])
    matched = es.match_earnings_to_sue(ev_df, sue_df, fy_end_month=5)
    r_q4 = matched[matched["accession_number"] == "A2"].iloc[0]
    r_sup = matched[matched["accession_number"] == "A1"].iloc[0]
    assert r_q4["matched_fiscal_period"] == "Q4" and abs(r_q4["sue"] - 1.25) < 1e-12
    assert r_q4["is_supplemental_202"] == False
    assert r_sup["is_supplemental_202"] == True and pd.isna(r_sup["sue"])


def test_phase3_benjamini_hochberg_fdr():
    """14) Benjamini-Hochberg FDR q-values match exact hand calculation."""
    from erp_core.macro import benjamini_hochberg
    p = [0.001, 0.01, 0.04, 0.20]  # m = 4
    # Sorted: 0.001*4/1=0.004, 0.01*4/2=0.02, 0.04*4/3=0.05333, 0.20*4/4=0.20
    q = benjamini_hochberg(p)
    assert np.allclose(q, [0.004, 0.02, 0.04 * 4 / 3, 0.20], atol=1e-12)
