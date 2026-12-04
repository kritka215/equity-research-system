import { formatDays, formatMillions, formatMultiple, formatPct } from "./format";

type Row = Record<string, unknown>;

export interface StructuredInsight {
  id: string;
  category:
    | "Growth"
    | "Profitability"
    | "Expense Structure"
    | "Liquidity & Leverage"
    | "Working Capital"
    | "Cash Flow Quality"
    | "DuPont"
    | "Banking";
  materiality: "High" | "Medium" | "Low";
  severity: "positive" | "neutral" | "caution";
  headline: string;
  observation: string;
  numericalEvidence: string;
  historicalComparison: string;
  financialSignificance: string;
  hypotheses: string[];
  nextSteps: string[];
  sourceRef: string;
}

function toNum(v: unknown): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function sortByFy(rows: Row[]): Row[] {
  return [...rows].sort((a, b) => Number(a.fiscal_year ?? a.year ?? 0) - Number(b.fiscal_year ?? b.year ?? 0));
}

export function generateStructuredInsights({
  isBank,
  hist,
  ratios,
  workingCapital,
  dupont,
  currency = "USD",
}: {
  isBank: boolean;
  hist: Row[];
  ratios: Row[];
  workingCapital: Row[];
  dupont: Row[];
  currency?: string;
}): StructuredInsight[] {
  const insights: StructuredInsight[] = [];
  const hSorted = sortByFy(hist);
  const rSorted = sortByFy(ratios);
  const wSorted = sortByFy(workingCapital);
  const dSorted = sortByFy(dupont);

  if (isBank && rSorted.length >= 2) {
    const prev = rSorted[rSorted.length - 2];
    const curr = rSorted[rSorted.length - 1];
    const fy = `FY${curr.fiscal_year ?? ""}`;
    const prevFy = `FY${prev.fiscal_year ?? ""}`;
    const nimC = toNum(curr.nim_on_avg_assets);
    const nimP = toNum(prev.nim_on_avg_assets);
    const ctiC = toNum(curr.cost_to_income_ratio);
    const provC = toNum(curr.provision_to_loans);
    const ltdC = toNum(curr.loans_to_deposits);
    const roeC = toNum(curr.roe);

    if (nimC !== null) {
      const bps = nimP !== null ? Math.round((nimC - nimP) * 10000) : null;
      insights.push({
        id: "bank_nim",
        category: "Banking",
        materiality: "High",
        severity: bps !== null && bps < -15 ? "caution" : bps !== null && bps > 10 ? "positive" : "neutral",
        headline: `Net Interest Margin at ${formatPct(nimC, 2)} (${fy})`,
        observation: `Net interest margin on average assets stood at ${formatPct(nimC, 2)} in ${fy}${
          roeC !== null ? ` alongside ROE of ${formatPct(roeC, 1)}` : ""
        }.`,
        numericalEvidence: `NIM: ${formatPct(nimC, 2)}${ctiC !== null ? ` | Cost-to-Income: ${formatPct(ctiC, 1)}` : ""}`,
        historicalComparison: nimP !== null ? `${bps! >= 0 ? "+" : ""}${bps} bps YoY vs. ${formatPct(nimP, 2)} in ${prevFy}` : "Prior period unavailable",
        financialSignificance: "Spread income and operating cost efficiency determine core pre-provision net revenue durability.",
        hypotheses: [
          "Deposit beta repricing and asset yield mix shift drive net interest margin sensitivity.",
          "Fee income diversification offsets rate-cycle spread normalization.",
        ],
        nextSteps: [
          "Review quarterly deposit cost trends and NII sensitivity disclosures.",
          "Compare ROTCE against modeled cost of equity in the Residual Income schedule.",
        ],
        sourceRef: "banking_performance.csv",
      });
    }

    if (provC !== null || ltdC !== null) {
      insights.push({
        id: "bank_credit",
        category: "Banking",
        materiality: "Medium",
        severity: provC !== null && provC > 0.01 ? "caution" : "neutral",
        headline: `Credit Provisioning & Funding Balance (${fy})`,
        observation: `Credit loss provisioning stood at ${provC !== null ? formatPct(provC, 2) : "N/A"} of loans${
          ltdC !== null ? ` with a Loans-to-Deposits ratio of ${formatPct(ltdC, 1)}` : ""
        }.`,
        numericalEvidence: `Provision/Loans: ${provC !== null ? formatPct(provC, 2) : "N/A"} | Loans/Deposits: ${ltdC !== null ? formatPct(ltdC, 1) : "N/A"}`,
        historicalComparison: `Evaluated against ${prevFy} credit cycle baseline`,
        financialSignificance: "Conservative loan-to-deposit funding limits wholesale funding risk while provisioning reflects credit-loss expectations.",
        hypotheses: [
          "Reserve builds or releases reflect consumer and commercial credit normalization.",
        ],
        nextSteps: [
          "Inspect net charge-off trends and non-performing asset ratios in latest 10-K/10-Q.",
        ],
        sourceRef: "jpm_banking_history.csv / banking_performance.csv",
      });
    }
    return insights;
  }

  // Industrial / Tech / Consumer insights
  if (hSorted.length >= 2) {
    const prev = hSorted[hSorted.length - 2];
    const curr = hSorted[hSorted.length - 1];
    const fy = `FY${curr.fiscal_year ?? ""}`;
    const prevFy = `FY${prev.fiscal_year ?? ""}`;

    const revC = toNum(curr.revenue);
    const revP = toNum(prev.revenue);
    const ebitC = toNum(curr.operating_income ?? curr.ebit);
    const ebitP = toNum(prev.operating_income ?? prev.ebit);
    const revG = revC !== null && revP !== null && revP > 0 ? (revC - revP) / revP : null;
    const ebitG = ebitC !== null && ebitP !== null && ebitP !== 0 ? (ebitC - ebitP) / Math.abs(ebitP) : null;

    // C1 / C2: Growth & Operating Leverage Divergence
    if (revG !== null && ebitG !== null) {
      const spread = ebitG - revG;
      const isCompression = spread < -0.04;
      const isLeverage = spread > 0.04;
      insights.push({
        id: "growth_op_lev",
        category: isCompression || isLeverage ? "Profitability" : "Growth",
        materiality: Math.abs(spread) > 0.08 ? "High" : "Medium",
        severity: isCompression ? "caution" : isLeverage ? "positive" : "neutral",
        headline: isCompression
          ? `Negative Operating Leverage: EBIT (${formatPct(ebitG, 1, true)}) Lagged Revenue (${formatPct(revG, 1, true)})`
          : isLeverage
          ? `Positive Operating Leverage: EBIT (${formatPct(ebitG, 1, true)}) Outpaced Revenue (${formatPct(revG, 1, true)})`
          : `Top-Line & Operating Profit Moved Broadly in Line (${fy})`,
        observation: `In ${fy}, revenue changed ${formatPct(revG, 1, true)} to ${formatMillions(revC, currency)} while EBIT moved ${formatPct(ebitG, 1, true)} to ${formatMillions(ebitC, currency)}.`,
        numericalEvidence: `Rev YoY: ${formatPct(revG, 1, true)} | EBIT YoY: ${formatPct(ebitG, 1, true)} | Spread: ${formatPct(spread, 1, true)}`,
        historicalComparison: `Compared against ${prevFy} Revenue (${formatMillions(revP, currency)}) and EBIT (${formatMillions(ebitP, currency)})`,
        financialSignificance: isCompression
          ? "Costs grew faster than revenue, eroding operating profitability and reducing incremental return on capital."
          : isLeverage
          ? "Fixed-cost absorption or gross margin expansion boosted operating profit faster than top-line growth."
          : "Cost structure scaled proportionally with revenue.",
        hypotheses: isCompression
          ? [
              "Gross margin pressure from discounting, input inflation, or mix shift.",
              "SG&A or R&D deleverage on slower volume growth.",
            ]
          : [
              "Pricing power, favorable channel/product mix, or disciplined SG&A cost control.",
            ],
        nextSteps: [
          "Inspect Gross Margin vs. SG&A % Revenue decomposition in the Profitability tab.",
          "Check whether forecast EBIT margins assume mean reversion or sustained compression.",
        ],
        sourceRef: "canonical_annual_history.csv",
      });
    }

    // C3: Expense Structure (SG&A % Revenue)
    const sgaC = toNum(curr.sga);
    const sgaP = toNum(prev.sga);
    if (sgaC !== null && sgaP !== null && revC && revP) {
      const sgaPctC = sgaC / revC;
      const sgaPctP = sgaP / revP;
      const bps = Math.round((sgaPctC - sgaPctP) * 10000);
      if (Math.abs(bps) >= 30) {
        insights.push({
          id: "expense_sga",
          category: "Expense Structure",
          materiality: Math.abs(bps) >= 100 ? "High" : "Medium",
          severity: bps > 0 ? "caution" : "positive",
          headline: `SG&A Intensity ${bps > 0 ? "Increased" : "Improved"} by ${Math.abs(bps)} bps to ${formatPct(sgaPctC, 1)} of Revenue`,
          observation: `SG&A expenses moved from ${formatPct(sgaPctP, 1)} of revenue in ${prevFy} to ${formatPct(sgaPctC, 1)} in ${fy}.`,
          numericalEvidence: `SG&A ${fy}: ${formatMillions(sgaC, currency)} (${formatPct(sgaPctC, 1)}) vs. ${prevFy}: ${formatMillions(sgaP, currency)} (${formatPct(sgaPctP, 1)})`,
          historicalComparison: `${bps >= 0 ? "+" : ""}${bps} bps YoY change`,
          financialSignificance: bps > 0 ? "Overhead and demand-creation spend absorbed gross margin dollars." : "Operating expense discipline expanded EBIT margin.",
          hypotheses: bps > 0
            ? ["Elevated marketing/brand investment or fixed-cost deleverage on softer top-line demand."]
            : ["Restructuring savings or scale efficiencies in corporate overhead."],
          nextSteps: ["Cross-check management SG&A guidance and restructuring notes in Filings & NLP."],
          sourceRef: "canonical_annual_history.csv",
        });
      }
    }

    // C5: Inventory vs Revenue Divergence
    const invC = toNum(curr.inventory);
    const invP = toNum(prev.inventory);
    if (invC !== null && invP !== null && invP > 0 && revG !== null) {
      const invG = (invC - invP) / invP;
      const gap = invG - revG;
      if (Math.abs(gap) >= 0.06) {
        insights.push({
          id: "wc_inv_div",
          category: "Working Capital",
          materiality: Math.abs(gap) >= 0.12 ? "High" : "Medium",
          severity: gap > 0.06 ? "caution" : "positive",
          headline: gap > 0
            ? `Inventory Grew ${formatPct(invG, 1, true)} vs. Revenue ${formatPct(revG, 1, true)} — Buildup Flag`
            : `Inventory Contraction (${formatPct(invG, 1, true)}) Outpaced Revenue (${formatPct(revG, 1, true)})`,
          observation: `Inventories ended ${fy} at ${formatMillions(invC, currency)} (${formatPct(invG, 1, true)} YoY), diverging from revenue growth of ${formatPct(revG, 1, true)}.`,
          numericalEvidence: `Inventory YoY: ${formatPct(invG, 1, true)} | Revenue YoY: ${formatPct(revG, 1, true)} | Divergence: ${formatPct(gap, 1, true)}`,
          historicalComparison: `${prevFy} ending inventory was ${formatMillions(invP, currency)}`,
          financialSignificance: gap > 0
            ? "Excess inventory ties up operating cash and elevates markdown/gross-margin risk in subsequent quarters."
            : "Leaner inventory posture releases working capital cash and reduces obsolescence risk.",
          hypotheses: gap > 0
            ? ["Slower sell-through or pre-seasonal stock build ahead of demand.", "Supply-chain timing shifts."]
            : ["Intentional inventory destocking or tighter supply planning."],
          nextSteps: ["Inspect DIO trend and gross margin assumptions in Forecasts."],
          sourceRef: "canonical_annual_history.csv / performance_working_capital.csv",
        });
      }
    }
  }

  // C6: Cash Conversion & Earnings Quality
  if (rSorted.length >= 2) {
    const prev = rSorted[rSorted.length - 2];
    const curr = rSorted[rSorted.length - 1];
    const fy = `FY${curr.fiscal_year ?? ""}`;
    const prevFy = `FY${prev.fiscal_year ?? ""}`;
    const cfoNi = toNum(curr.cfo_to_net_income);
    const fcfM = toNum(curr.fcf_margin);
    const ndEbitda = toNum(curr.net_debt_to_ebitda);
    const currRatio = toNum(curr.current_ratio);

    if (cfoNi !== null) {
      const cfoTag =
        cfoNi >= 1.0 ? "(Strong >= 1.0x)" : "(Below 1.0x target)";
      insights.push({
        id: "cf_quality",
        category: "Cash Flow Quality",
        materiality: cfoNi < 0.85 ? "High" : "Medium",
        severity: cfoNi >= 1.0 ? "positive" : cfoNi < 0.8 ? "caution" : "neutral",
        headline: cfoNi >= 1.0
          ? `Strong Cash Conversion: CFO Covered ${formatMultiple(cfoNi, 2)} of Net Income (${fy})`
          : `Sub-1.0x Cash Conversion: CFO Covered ${formatMultiple(cfoNi, 2)} of Net Income (${fy})`,
        observation: `Operating cash flow conversion was ${formatMultiple(cfoNi, 2)} ${cfoTag} in ${fy}${
          fcfM !== null ? `, with a Free Cash Flow margin of ${formatPct(fcfM, 1)}` : ""
        }.`,
        numericalEvidence: `CFO/NI: ${formatMultiple(cfoNi, 2)} ${cfoTag}${fcfM !== null ? ` | FCF Margin: ${formatPct(fcfM, 1)}` : ""}`,
        historicalComparison: `Prior period (${prevFy}) CFO/NI was ${formatMultiple(toNum(prev.cfo_to_net_income), 2)}`,
        financialSignificance: cfoNi >= 1.0
          ? "Accounting earnings are backed by real operating cash inflows."
          : "Working capital absorption or non-cash earnings reduced cash realization.",
        hypotheses: cfoNi < 1.0
          ? ["Receivables/inventory build or timing of tax/supplier payments.", "Elevated accruals relative to cash collections."]
          : ["D&A / SBC non-cash add-backs and disciplined working capital management."],
        nextSteps: ["Cross-check Sloan Accruals and Beneish M-Score in Forensic Analysis."],
        sourceRef: "performance_ratios.csv / performance_cash_flow_quality.csv",
      });
    }

    if (ndEbitda !== null || currRatio !== null) {
      const ndTag =
        ndEbitda === null
          ? ""
          : ndEbitda < 0
          ? " (Net Cash Position)"
          : ndEbitda <= 1.5
          ? " (Low Leverage)"
          : ndEbitda > 3.0
          ? " (Elevated Leverage)"
          : "";
      insights.push({
        id: "liq_lev",
        category: "Liquidity & Leverage",
        materiality: ndEbitda !== null && ndEbitda > 2.5 ? "High" : "Medium",
        severity: ndEbitda !== null && ndEbitda > 3.0 ? "caution" : ndEbitda !== null && ndEbitda <= 1.5 ? "positive" : "neutral",
        headline: `Balance Sheet Leverage & Liquidity Posture (${fy})`,
        observation: `Net Debt / EBITDA stood at ${ndEbitda !== null ? `${formatMultiple(ndEbitda, 2)}${ndTag}` : "N/A"} with a Current Ratio of ${currRatio !== null ? formatMultiple(currRatio, 2) : "N/A"}.`,
        numericalEvidence: `Net Debt/EBITDA: ${ndEbitda !== null ? `${formatMultiple(ndEbitda, 2)}${ndTag}` : "N/A"} | Current Ratio: ${currRatio !== null ? formatMultiple(currRatio, 2) : "N/A"}`,
        historicalComparison: `Prior period (${prevFy}) Net Debt/EBITDA: ${formatMultiple(toNum(prev.net_debt_to_ebitda), 2)}`,
        financialSignificance: "Determines refinancing resilience, dividend/buyback capacity, and WACC debt-beta risk.",
        hypotheses: ["Capital return (buybacks/dividends) vs. debt paydown drives net leverage trajectory."],
        nextSteps: ["Verify lease liabilities and IFRS 16 / ASC 842 adjustments in Valuation."],
        sourceRef: "performance_ratios.csv",
      });
    }
  }

  // C5: Cash Conversion Cycle
  if (wSorted.length >= 2) {
    const prev = wSorted[wSorted.length - 2];
    const curr = wSorted[wSorted.length - 1];
    const fy = `FY${curr.fiscal_year ?? ""}`;
    const cccC = toNum(curr.ccc);
    const cccP = toNum(prev.ccc);
    if (cccC !== null && cccP !== null) {
      const delta = cccC - cccP;
      if (Math.abs(delta) >= 2) {
        insights.push({
          id: "wc_ccc",
          category: "Working Capital",
          materiality: Math.abs(delta) >= 8 ? "High" : "Medium",
          severity: delta < 0 ? "positive" : "caution",
          headline: `Cash Conversion Cycle ${delta > 0 ? "Lengthened" : "Shortened"} by ${Math.abs(delta).toFixed(1)} Days to ${formatDays(cccC)}`,
          observation: `CCC moved from ${formatDays(cccP)} to ${formatDays(cccC)} in ${fy} (DIO ${formatDays(curr.dio)}, DSO ${formatDays(curr.dso)}, DPO ${formatDays(curr.dpo)}).`,
          numericalEvidence: `DIO: ${formatDays(curr.dio)} | DSO: ${formatDays(curr.dso)} | DPO: ${formatDays(curr.dpo)} | CCC: ${formatDays(cccC)}`,
          historicalComparison: `${delta >= 0 ? "+" : ""}${delta.toFixed(1)} days YoY vs. FY${prev.fiscal_year ?? ""}`,
          financialSignificance: delta > 0 ? "Longer cash cycle ties up incremental working capital." : "Faster cash cycle improves FCF conversion.",
          hypotheses: ["Changes in inventory holding days or supplier payment terms."],
          nextSteps: ["Monitor working capital assumptions in the Forecast Model."],
          sourceRef: "performance_working_capital.csv",
        });
      }
    }
  }

  // C7: DuPont ROE Decomposition
  if (dSorted.length >= 2) {
    const prev = dSorted[dSorted.length - 2];
    const curr = dSorted[dSorted.length - 1];
    const fy = `FY${curr.fiscal_year ?? ""}`;
    const roeC = toNum(curr.roe_3step ?? curr.roe_direct);
    const roeP = toNum(prev.roe_3step ?? prev.roe_direct);
    if (roeC !== null && roeP !== null) {
      const bps = Math.round((roeC - roeP) * 10000);
      insights.push({
        id: "dupont_roe",
        category: "DuPont",
        materiality: Math.abs(bps) >= 300 ? "High" : "Medium",
        severity: bps >= 100 ? "positive" : bps <= -200 ? "caution" : "neutral",
        headline: `DuPont ROE ${bps >= 0 ? "Expanded" : "Compressed"} ${bps >= 0 ? "+" : ""}${bps} bps to ${formatPct(roeC, 1)} (${fy})`,
        observation: `3-Step DuPont ROE moved from ${formatPct(roeP, 1)} to ${formatPct(roeC, 1)} = Net Margin (${formatPct(curr.net_margin, 1)}) × Asset Turnover (${formatMultiple(curr.asset_turnover, 2)}) × Equity Multiplier (${formatMultiple(curr.equity_multiplier, 2)}).`,
        numericalEvidence: `Net Margin: ${formatPct(curr.net_margin, 1)} | Asset Turnover: ${formatMultiple(curr.asset_turnover, 2)} | Equity Multiplier: ${formatMultiple(curr.equity_multiplier, 2)} | ROE: ${formatPct(roeC, 1)}`,
        historicalComparison: `Prior year: Net Margin ${formatPct(prev.net_margin, 1)}, Turnover ${formatMultiple(prev.asset_turnover, 2)}, Multiplier ${formatMultiple(prev.equity_multiplier, 2)}`,
        financialSignificance: "Separates genuine operational profitability and asset efficiency from financial leverage.",
        hypotheses: ["ROE shifts driven by margin compression/expansion vs. buyback-induced equity multiplier changes."],
        nextSteps: ["Review 5-Step DuPont (Tax Burden & Interest Burden) in the Financial Analysis module."],
        sourceRef: "performance_dupont.csv",
      });
    }
  }

  return insights;
}
