from pathlib import Path
import math
import yaml
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FACTS_PATH = ROOT / "data" / "processed" / "nike_normalized_financial_facts.csv"
ASSUMPTIONS_PATH = ROOT / "config" / "nike_dcf_assumptions.yaml"
OUTPUT_DIR = ROOT / "data" / "processed"


def load_inputs():
    if not FACTS_PATH.exists():
        raise FileNotFoundError(f"Financial facts file not found: {FACTS_PATH}")
    if not ASSUMPTIONS_PATH.exists():
        raise FileNotFoundError(f"Assumptions file not found: {ASSUMPTIONS_PATH}")
    facts = pd.read_csv(FACTS_PATH)
    with ASSUMPTIONS_PATH.open("r", encoding="utf-8") as f:
        assumptions = yaml.safe_load(f)
    facts["fiscal_year"] = pd.to_numeric(facts["fiscal_year"], errors="coerce")
    facts["value"] = pd.to_numeric(facts["value"], errors="coerce")
    return facts, assumptions


def get_fact(facts, metric, fiscal_year, period_type=None, fiscal_period=None):
    rows = facts[(facts.metric == metric) & (facts.fiscal_year == fiscal_year)].copy()
    if period_type is not None:
        rows = rows[rows.period_type.astype(str).str.lower() == period_type.lower()]
    if fiscal_period is not None:
        rows = rows[rows.fiscal_period.astype(str).str.upper() == fiscal_period.upper()]
    rows = rows.dropna(subset=["value"])
    if rows.empty:
        raise ValueError(f"Missing {metric} for FY{fiscal_year} ({period_type=}, {fiscal_period=})")
    # Use latest filed observation if duplicate economic periods exist.
    if "filed_date" in rows.columns:
        rows = rows.sort_values("filed_date")
    return float(rows.iloc[-1].value)


def get_base_year(facts):
    annual = facts[(facts.period_type.astype(str).str.lower() == "annual") &
                   (facts.fiscal_period.astype(str).str.upper() == "FY")]
    if annual.empty:
        raise ValueError("No annual FY observations found in normalized financial facts.")
    year = int(annual.fiscal_year.max())
    revenue = get_fact(facts, "revenue", year, "annual", "FY")
    da = get_fact(facts, "depreciation_amortization", year, "annual", "FY")
    capex = abs(get_fact(facts, "capital_expenditure", year, "annual", "FY"))
    # Balance sheet observations are stored at fiscal Q4 in this dataset.
    ar = get_fact(facts, "accounts_receivable", year, fiscal_period="Q4")
    inventory = get_fact(facts, "inventory", year, fiscal_period="Q4")
    ap = get_fact(facts, "accounts_payable", year, fiscal_period="Q4")
    cash = get_fact(facts, "cash_and_equivalents", year, fiscal_period="Q4")
    debt = get_fact(facts, "long_term_debt", year, fiscal_period="Q4")
    nwc = ar + inventory - ap
    return {
        "fiscal_year": year, "revenue": revenue,
        "da_ratio": da / revenue, "capex_ratio": capex / revenue,
        "nwc": nwc, "nwc_ratio": nwc / revenue,
        "cash": cash, "long_term_debt": debt,
    }


def calculate_wacc(market, base):
    cost_equity = market["risk_free_rate"] + market["beta"] * market["equity_risk_premium"]
    market_cap = market["share_price"] * market["diluted_shares"]
    debt = base["long_term_debt"]
    total_capital = market_cap + debt
    equity_weight = market_cap / total_capital
    debt_weight = debt / total_capital
    after_tax_cost_debt = market["cost_of_debt"] * (1 - market["tax_rate"])
    wacc = equity_weight * cost_equity + debt_weight * after_tax_cost_debt
    return {
        "cost_of_equity": cost_equity, "market_cap": market_cap,
        "debt_used": debt, "equity_weight": equity_weight,
        "debt_weight": debt_weight, "after_tax_cost_debt": after_tax_cost_debt,
        "wacc": wacc,
    }


def build_forecast(base, forecast_assumptions, tax_rate):
    years = forecast_assumptions["fiscal_years"]
    growth = forecast_assumptions["revenue_growth"]
    margins = forecast_assumptions["operating_margin"]
    if not (len(years) == len(growth) == len(margins)):
        raise ValueError("Fiscal years, revenue growth and operating margins must have equal lengths.")
    da_ratio = forecast_assumptions.get("da_as_revenue") or base["da_ratio"]
    capex_ratio = forecast_assumptions.get("capex_as_revenue") or base["capex_ratio"]
    nwc_ratio = forecast_assumptions.get("operating_nwc_as_revenue")
    if nwc_ratio is None:
        nwc_ratio = base["nwc_ratio"]

    prior_revenue = base["revenue"]
    prior_nwc = base["nwc"]
    records = []
    for year, g, margin in zip(years, growth, margins):
        revenue = prior_revenue * (1 + g)
        ebit = revenue * margin
        cash_taxes = max(ebit, 0) * tax_rate
        nopat = ebit - cash_taxes
        da = revenue * da_ratio
        capex = revenue * capex_ratio
        nwc = revenue * nwc_ratio
        change_nwc = nwc - prior_nwc
        fcff = nopat + da - capex - change_nwc
        records.append({
            "fiscal_year": year, "revenue": revenue, "revenue_growth": g,
            "operating_margin": margin, "ebit": ebit, "cash_taxes": cash_taxes,
            "nopat": nopat, "depreciation_amortization": da,
            "capital_expenditure": capex, "operating_nwc": nwc,
            "change_in_nwc": change_nwc, "fcff": fcff,
        })
        prior_revenue, prior_nwc = revenue, nwc
    return pd.DataFrame(records)


def value_dcf(forecast, wacc, terminal_growth, base):
    if wacc <= terminal_growth:
        raise ValueError("WACC must exceed terminal growth.")
    periods = np.arange(1, len(forecast) + 1)
    df = forecast.copy()
    df["discount_period"] = periods
    df["discount_factor"] = 1 / ((1 + wacc) ** periods)
    df["pv_fcff"] = df.fcff * df.discount_factor
    pv_explicit = df.pv_fcff.sum()
    terminal_fcff = float(df.iloc[-1].fcff) * (1 + terminal_growth)
    terminal_value = terminal_fcff / (wacc - terminal_growth)
    pv_terminal = terminal_value / ((1 + wacc) ** len(df))
    enterprise_value = pv_explicit + pv_terminal
    # Provisional bridge: supplied facts currently include cash and long-term debt only.
    net_debt = base["long_term_debt"] - base["cash"]
    equity_value = enterprise_value - net_debt
    market = None
    return df, {
        "wacc": wacc, "terminal_growth": terminal_growth,
        "pv_explicit_fcff": pv_explicit, "terminal_value": terminal_value,
        "pv_terminal_value": pv_terminal, "enterprise_value": enterprise_value,
        "terminal_value_share_of_ev": pv_terminal / enterprise_value if enterprise_value else np.nan,
        "cash": base["cash"], "long_term_debt": base["long_term_debt"],
        "net_debt_including_only_long_term_debt": net_debt,
        "equity_value_provisional": equity_value,
    }


def build_sensitivity(forecast, base, market, wacc_values, growth_values):
    rows = []
    for wacc in wacc_values:
        row = {"wacc": wacc}
        for growth in growth_values:
            _, v = value_dcf(forecast, wacc, growth, base)
            equity_value = v["equity_value_provisional"]
            row[f"g_{growth:.3f}"] = equity_value / market["diluted_shares"]
        rows.append(row)
    return pd.DataFrame(rows)


def main():
    facts, cfg = load_inputs()
    market = cfg["market"]
    base = get_base_year(facts)
    tax_rate = market["tax_rate"]
    wacc_inputs = calculate_wacc(market, base)
    forecast = build_forecast(base, cfg["forecast"], tax_rate)
    discounted, valuation = value_dcf(
        forecast, wacc_inputs["wacc"], cfg["valuation"]["terminal_growth"], base
    )
    valuation.update(wacc_inputs)
    valuation.update({
        "valuation_date": cfg["valuation"]["valuation_date"],
        "base_fiscal_year": base["fiscal_year"],
        "base_revenue": base["revenue"],
        "share_price_reference": market["share_price"],
        "diluted_shares_assumed": market["diluted_shares"],
        "implied_value_per_share_provisional": valuation["equity_value_provisional"] / market["diluted_shares"],
        "upside_downside_provisional": (valuation["equity_value_provisional"] / market["diluted_shares"] / market["share_price"]) - 1,
    })
    sensitivity = build_sensitivity(
        forecast, base, market,
        cfg["wacc_sensitivity"]["values"],
        cfg["terminal_growth_sensitivity"]["values"],
    )
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    forecast.to_csv(OUTPUT_DIR / "nike_dcf_forecast.csv", index=False)
    discounted.to_csv(OUTPUT_DIR / "nike_dcf_discounted_cash_flows.csv", index=False)
    sensitivity.to_csv(OUTPUT_DIR / "nike_dcf_sensitivity_per_share.csv", index=False)
    pd.DataFrame([valuation]).to_csv(OUTPUT_DIR / "nike_dcf_valuation_summary.csv", index=False)

    print("\nNIKE DCF | valuation date:", cfg["valuation"]["valuation_date"])
    print(f"Base year FY{base['fiscal_year']} revenue: ${base['revenue']/1e9:,.2f}bn")
    print(f"Cost of equity: {wacc_inputs['cost_of_equity']:.2%}")
    print(f"Calculated WACC (provisional): {wacc_inputs['wacc']:.2%}")
    print(f"Enterprise value: ${valuation['enterprise_value']/1e9:,.2f}bn")
    print(f"Provisional implied value/share: ${valuation['implied_value_per_share_provisional']:.2f}")
    print(f"Reference share price: ${market['share_price']:.2f}")
    print(f"Provisional upside/downside: {valuation['upside_downside_provisional']:.1%}")
    print("\nForecast:")
    print(forecast[["fiscal_year", "revenue", "operating_margin", "ebit", "fcff"]].to_string(index=False))
    print("\nSensitivity (implied value per share):")
    print(sensitivity.to_string(index=False))
    print("\nSaved DCF outputs to:", OUTPUT_DIR)
    print("NOTE: Provisional equity bridge excludes lease liabilities, current debt and short-term investments.")


if __name__ == "__main__":
    main()
