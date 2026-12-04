import { describe, expect, it } from "vitest";
import {
  currencySymbol,
  formatCurrency,
  formatDays,
  formatMetricByKey,
  formatMillions,
  formatMultiple,
  formatNum,
  formatPct,
  humanizeMetricKey,
  sanitizeEmbeddedTokens,
  sanitizeLabel,
  currencyMillionsHeader,
} from "../lib/format";

describe("format utilities", () => {
  it("formats USD, INR, and EUR currencies cleanly and handles nulls as N/A", () => {
    expect(currencySymbol("USD")).toBe("$");
    expect(currencySymbol("INR")).toBe("₹");
    expect(currencySymbol("EUR")).toBe("€");

    expect(formatCurrency(46.6339, "USD")).toBe("$46.63");
    expect(formatCurrency(-15.5, "EUR")).toBe("-€15.50");
    expect(formatCurrency(null, "USD")).toBe("N/A");
    expect(formatCurrency(Number.NaN, "INR")).toBe("N/A");

    expect(formatMillions(95443, "USD")).toBe("$95,443.0M");
    expect(formatPct(0.417, 1, true)).toBe("+41.7%");
    expect(formatNum(undefined)).toBe("N/A");
    expect(formatMultiple(2.456)).toBe("2.46x");
    expect(formatDays(103.14)).toBe("103.1 days");
  });

  it("formats metrics by key with proper units instead of raw decimals", () => {
    expect(formatMetricByKey("gross_margin", 0.45, "USD")).toBe("45.0%");
    expect(formatMetricByKey("roe", 0.254, "USD")).toBe("25.4%");
    expect(formatMetricByKey("current_ratio", 2.41, "USD")).toBe("2.41x");
    expect(formatMetricByKey("ccc", 103.1, "USD")).toBe("103.1 days");
    expect(formatMetricByKey("eps_diluted", 3.73, "USD")).toBe("$3.73");
    expect(formatMetricByKey("revenue", 51362, "USD")).toBe("$51,362.0M");
    expect(humanizeMetricKey("cfo_to_net_income")).toBe("CFO / Net Income (Cash Conversion)");
    // DuPont unit correctness (Issue 1)
    expect(formatMetricByKey("roe_3step", 0.2214, "USD")).toBe("22.1%");
    expect(formatMetricByKey("roe_5step", 0.2214, "USD")).toBe("22.1%");
    expect(formatMetricByKey("equity_multiplier", 2.67, "USD")).toBe("2.67x");
    expect(formatMetricByKey("tax_burden", 0.797, "USD")).toBe("0.80x");
    expect(formatMetricByKey("interest_burden", 1.027, "USD")).toBe("1.03x");
    expect(formatMetricByKey("recon_error_3step", 2.77e-17, "USD")).toBe("0.0000 (Reconciled)");

    expect(sanitizeLabel("consumer_retail")).toBe("Consumer Retail");
    expect(sanitizeLabel("dcf_fcff_and_comps")).toBe("DCF (FCFF) & Comps");
    expect(sanitizeLabel("us_gaap")).toBe("US GAAP");
    expect(sanitizeLabel("supply_chain_manufacturing")).toBe("Supply Chain & Manufacturing");
    expect(sanitizeEmbeddedTokens("New YoY risk in supply_chain_manufacturing")).toBe(
      "New YoY risk in Supply Chain & Manufacturing",
    );
    expect(currencyMillionsHeader("USD")).toBe("($M)");
    expect(currencyMillionsHeader("INR")).toBe("(₹M)");
    expect(currencyMillionsHeader("EUR")).toBe("(€M)");

    // Industry unit correctness
    expect(formatMetricByKey("gm_5y_mean", 0.5969, "USD")).toBe("59.7%");
    expect(formatMetricByKey("fy25_dio_days", 142.8, "USD")).toBe("142.8 days");
    expect(formatMetricByKey("group_sample_hhi", 6120.4, "USD")).toBe("6,120.4");
    expect(formatMetricByKey("cotton_usd_cents_lb", 70.42, "USD")).toBe("70.4¢/lb");
    expect(formatMetricByKey("wti_oil_usd_bbl", 48.73, "USD")).toBe("$48.73/bbl");
    expect(formatMetricByKey("n_segments", 3, "USD")).toBe("3");
    expect(formatMetricByKey("fiscal_years", 2027, "USD")).toBe("FY2027");
  });
});
