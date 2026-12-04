import { describe, expect, it } from "vitest";
import { buildFinancialInsights, buildForecastInsights, buildValuationInsight } from "../lib/analytics";

describe("analytics commentary generators", () => {
  it("builds financial insights from historical ratio series", () => {
    const ratios = [
      { fiscal_year: 2023, gross_margin: 0.435, ebit_margin: 0.116, cfo_to_net_income: 1.15, fcf_margin: 0.095, net_debt_to_ebitda: 0.25, current_ratio: 2.7, roe: 0.34 },
      { fiscal_year: 2024, gross_margin: 0.446, ebit_margin: 0.131, cfo_to_net_income: 1.3, fcf_margin: 0.123, net_debt_to_ebitda: 0.12, current_ratio: 2.4, roe: 0.395 },
    ];
    const wc = [
      { fiscal_year: 2023, dio: 108.4, dso: 31.2, dpo: 34.0, ccc: 105.6 },
      { fiscal_year: 2024, dio: 102.0, dso: 30.5, dpo: 29.4, ccc: 103.1 },
    ];
    const insights = buildFinancialInsights(ratios, wc, [], "USD");
    expect(insights.length).toBeGreaterThanOrEqual(3);
    expect(insights[0].summary).toContain("13.1%");
    expect(insights[0].summary).toContain("+150 bps");
    expect(insights[3].summary).toContain("103.1 days");
  });

  it("builds forecast and valuation insights cleanly", () => {
    const f = [
      { fiscal_year: 2025, revenue: 52000, ebit_margin: 0.12 },
      { fiscal_year: 2029, revenue: 65000, ebit_margin: 0.145 },
    ];
    const fInsights = buildForecastInsights(f, [{ fiscal_year: 2024, revenue: 51362, ebit: 6728 }], "USD");
    expect(fInsights.length).toBe(2);
    expect(fInsights[0].summary).toContain("$52,000.0M");
    expect(fInsights[1].summary).toContain("14.5%");

    const val = buildValuationInsight(75, 95, 65, 115, "DCF", "USD");
    expect(val?.severity).toBe("positive");
    expect(val?.summary).toContain("$95.00");
    expect(val?.summary).toContain("+26.7%");
  });
});
