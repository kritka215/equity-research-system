import { describe, expect, it } from "vitest";
import {
  formatStatementCell,
  INDUSTRIAL_INCOME_LINES,
  runStatementReconciliations,
} from "../lib/statements";
import { generateStructuredInsights } from "../lib/insightEngine";

describe("statement formatting and reconciliations", () => {
  it("formats reported, common-size, and YoY cells and reconciles 3 statements", () => {
    const prev = { fiscal_year: 2025, revenue: 40000, cost_of_revenue: 22000, gross_profit: 18000, operating_income: 5000, net_income: 4000, cfo: 4500, capex: -800, total_assets: 35000, total_liabilities: 20000, equity: 15000 };
    const curr = { fiscal_year: 2026, revenue: 44000, cost_of_revenue: 24200, gross_profit: 19800, operating_income: 4600, net_income: 3600, cfo: 3000, capex: -900, total_assets: 38000, total_liabilities: 22000, equity: 16000 };
    const gpDef = INDUSTRIAL_INCOME_LINES.find((l) => l.key === "gross_profit")!;
    expect(formatStatementCell(curr, prev, gpDef, "reported", "USD").text).toBe("$19,800.0M");
    expect(formatStatementCell(curr, prev, gpDef, "common_size", "USD").text).toBe("45.0%");
    expect(formatStatementCell(curr, prev, gpDef, "yoy", "USD").text).toBe("+10.0%");

    const recons = runStatementReconciliations([prev, curr], false, "USD");
    expect(recons.some((r) => r.id === "gp_identity" && r.status === "reconciled")).toBe(true);
    expect(recons.some((r) => r.id === "bs_identity" && r.status === "reconciled")).toBe(true);
  });

  it("generates structured multi-factor insights with hypotheses and next steps", () => {
    const hist = [
      { fiscal_year: 2025, revenue: 40000, operating_income: 5000, sga: 12000, inventory: 5000 },
      { fiscal_year: 2026, revenue: 44000, operating_income: 4600, sga: 14500, inventory: 6500 },
    ];
    const ratios = [
      { fiscal_year: 2025, cfo_to_net_income: 1.1, fcf_margin: 0.09, net_debt_to_ebitda: 0.4, current_ratio: 2.3 },
      { fiscal_year: 2026, cfo_to_net_income: 0.78, fcf_margin: 0.05, net_debt_to_ebitda: 0.8, current_ratio: 2.0 },
    ];
    const wc = [
      { fiscal_year: 2025, dio: 90, dso: 35, dpo: 40, ccc: 85 },
      { fiscal_year: 2026, dio: 105, dso: 38, dpo: 41, ccc: 102 },
    ];
    const dupont = [
      { fiscal_year: 2025, net_margin: 0.1, asset_turnover: 1.2, equity_multiplier: 2.2, roe_3step: 0.264 },
      { fiscal_year: 2026, net_margin: 0.08, asset_turnover: 1.15, equity_multiplier: 2.4, roe_3step: 0.221 },
    ];
    const insights = generateStructuredInsights({
      isBank: false,
      hist,
      ratios,
      workingCapital: wc,
      dupont,
      currency: "USD",
    });
    expect(insights.length).toBeGreaterThanOrEqual(5);
    expect(insights.some((i) => i.id === "growth_op_lev" && i.severity === "caution")).toBe(true);
    expect(insights.some((i) => i.id === "wc_inv_div" && i.severity === "caution")).toBe(true);
    expect(insights[0].hypotheses.length).toBeGreaterThan(0);
    expect(insights[0].nextSteps.length).toBeGreaterThan(0);
  });
});
