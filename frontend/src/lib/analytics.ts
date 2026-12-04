import { formatCurrency, formatMillions, formatMultiple, formatPct, formatDays } from "./format";

type Row = Record<string, unknown>;

export interface AnalyticalInsight {
  title: string;
  severity: "positive" | "neutral" | "caution";
  summary: string;
}

function toNum(v: unknown): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

function rowYear(r: Row | undefined): string {
  if (!r) return "";
  const y = r.fiscal_year ?? r.year ?? r.Year ?? r.forecast_year ?? r.period ?? r["Unnamed: 0"];
  return y !== undefined && y !== null && y !== "" ? String(y) : "";
}

function sortedByYear(rows: Row[]): Row[] {
  return [...rows].sort((a, b) => Number(rowYear(a) || 0) - Number(rowYear(b) || 0));
}

export function buildFinancialInsights(
  ratios: Row[],
  workingCapital: Row[],
  incomeRows: Row[],
  currency = "USD",
): AnalyticalInsight[] {
  const insights: AnalyticalInsight[] = [];
  const sortedRatios = sortedByYear(ratios);
  const sortedIncome = sortedByYear(incomeRows);
  const sortedWc = sortedByYear(workingCapital);

  if (sortedRatios.length >= 2) {
    const prev = sortedRatios[sortedRatios.length - 2];
    const latest = sortedRatios[sortedRatios.length - 1];
    const latestYr = latest.fiscal_year ?? "Latest";
    const prevYr = prev.fiscal_year ?? "Prior";

    const ebitLatest = toNum(latest.ebit_margin);
    const ebitPrev = toNum(prev.ebit_margin);
    const grossLatest = toNum(latest.gross_margin);
    const grossPrev = toNum(prev.gross_margin);

    if (ebitLatest !== null && ebitPrev !== null) {
      const bps = Math.round((ebitLatest - ebitPrev) * 10000);
      const dir = bps >= 15 ? "expanded" : bps <= -15 ? "compressed" : "remained stable";
      const sev: AnalyticalInsight["severity"] = bps >= 15 ? "positive" : bps <= -15 ? "caution" : "neutral";
      const grossText =
        grossLatest !== null && grossPrev !== null
          ? ` Gross margin moved from ${formatPct(grossPrev, 1)} to ${formatPct(grossLatest, 1)}.`
          : "";
      insights.push({
        title: "Operating Profitability Trend",
        severity: sev,
        summary: `EBIT margin ${dir} by ${bps >= 0 ? "+" : ""}${bps} bps YoY to ${formatPct(ebitLatest, 1)} in FY${latestYr} vs. ${formatPct(ebitPrev, 1)} in FY${prevYr}.${grossText}`,
      });
    } else if (toNum(latest.nim_on_avg_assets) !== null) {
      const nim = toNum(latest.nim_on_avg_assets)!;
      const cti = toNum(latest.cost_to_income_ratio);
      insights.push({
        title: "Banking Operating Efficiency",
        severity: "neutral",
        summary: `Net interest margin on average assets stood at ${formatPct(nim, 2)} in FY${latestYr}${
          cti !== null ? ` with a cost-to-income efficiency ratio of ${formatPct(cti, 1)}` : ""
        }.`,
      });
    }

    const cfoNi = toNum(latest.cfo_to_net_income);
    const fcfMargin = toNum(latest.fcf_margin);
    if (cfoNi !== null) {
      const qualitySev: AnalyticalInsight["severity"] = cfoNi >= 1.0 ? "positive" : cfoNi >= 0.75 ? "neutral" : "caution";
      insights.push({
        title: "Earnings-to-Cash Conversion",
        severity: qualitySev,
        summary: `Operating cash flow converted at ${formatMultiple(cfoNi, 2)} of net income in FY${latestYr}${
          fcfMargin !== null ? `, generating a ${formatPct(fcfMargin, 1)} free cash flow margin` : ""
        }.`,
      });
    }

    const ndEbitda = toNum(latest.net_debt_to_ebitda);
    const currentRatio = toNum(latest.current_ratio);
    const roe = toNum(latest.roe);
    if (ndEbitda !== null || currentRatio !== null) {
      const levSev: AnalyticalInsight["severity"] =
        ndEbitda !== null ? (ndEbitda <= 1.5 ? "positive" : ndEbitda <= 3.0 ? "neutral" : "caution") : "neutral";
      const parts: string[] = [];
      if (ndEbitda !== null) parts.push(`Net Debt / EBITDA of ${formatMultiple(ndEbitda, 2)}`);
      if (currentRatio !== null) parts.push(`current ratio of ${formatMultiple(currentRatio, 2)}`);
      if (roe !== null) parts.push(`ROE of ${formatPct(roe, 1)}`);
      insights.push({
        title: "Balance Sheet & Capital Efficiency",
        severity: levSev,
        summary: `FY${latestYr} balance sheet posture reflects ${parts.join(", ")}.`,
      });
    }
  }

  if (sortedWc.length >= 2) {
    const prev = sortedWc[sortedWc.length - 2];
    const latest = sortedWc[sortedWc.length - 1];
    const cccLatest = toNum(latest.ccc);
    const cccPrev = toNum(prev.ccc);
    if (cccLatest !== null && cccPrev !== null) {
      const delta = cccLatest - cccPrev;
      insights.push({
        title: "Working Capital Discipline",
        severity: delta <= -2 ? "positive" : delta >= 5 ? "caution" : "neutral",
        summary: `Cash conversion cycle stood at ${formatDays(cccLatest)} in FY${latest.fiscal_year ?? ""} (${
          delta >= 0 ? "+" : ""
        }${delta.toFixed(1)} days YoY vs. ${formatDays(cccPrev)}), driven by DIO ${formatDays(latest.dio)}, DSO ${formatDays(latest.dso)}, and DPO ${formatDays(latest.dpo)}.`,
      });
    }
  }

  if (sortedIncome.length >= 2 && insights.length === 0) {
    const prev = sortedIncome[sortedIncome.length - 2];
    const latest = sortedIncome[sortedIncome.length - 1];
    const revLatest = toNum(latest.revenue);
    const revPrev = toNum(prev.revenue);
    if (revLatest !== null && revPrev !== null && revPrev !== 0) {
      const g = (revLatest - revPrev) / Math.abs(revPrev);
      insights.push({
        title: "Top-Line Trajectory",
        severity: g >= 0.05 ? "positive" : g < 0 ? "caution" : "neutral",
        summary: `Revenue moved ${g >= 0 ? "up" : "down"} ${formatPct(Math.abs(g), 1)} YoY to ${formatMillions(revLatest, currency)} in FY${latest.fiscal_year ?? ""}.`,
      });
    }
  }

  return insights;
}

export function buildForecastInsights(
  baseIncome: Row[],
  histIncome: Row[],
  currency = "USD",
): AnalyticalInsight[] {
  if (!baseIncome.length) return [];
  const fSorted = sortedByYear(baseIncome);
  const firstF = fSorted[0];
  const lastF = fSorted[fSorted.length - 1];
  const revStart = toNum(firstF.revenue);
  const revEnd = toNum(lastF.revenue);
  const firstYr = rowYear(firstF) || "F+1";
  const lastYr = rowYear(lastF) || `F+${fSorted.length}`;
  const out: AnalyticalInsight[] = [];

  if (revStart !== null && revEnd !== null && revStart > 0 && fSorted.length > 1) {
    const years = Math.max(1, fSorted.length - 1);
    const cagr = Math.pow(revEnd / revStart, 1 / years) - 1;
    out.push({
      title: "Base-Case Revenue Trajectory",
      severity: cagr >= 0.05 ? "positive" : cagr < 0 ? "caution" : "neutral",
      summary: `Model projects revenue scaling from ${formatMillions(revStart, currency)} (FY${firstYr}) to ${formatMillions(revEnd, currency)} (FY${lastYr}), implying a ${formatPct(cagr, 1)} CAGR across the explicit forecast window.`,
    });
  }

  const lastMargin = toNum(lastF.ebit_margin ?? (toNum(lastF.ebit) !== null && revEnd ? toNum(lastF.ebit)! / revEnd : null));
  const histSorted = sortedByYear(histIncome);
  const latestHist = histSorted[histSorted.length - 1];
  const histRev = toNum(latestHist?.revenue);
  const histEbit = toNum(latestHist?.ebit ?? latestHist?.operating_income);
  const histMargin = histRev && histEbit !== null ? histEbit / histRev : null;

  if (lastMargin !== null) {
    const compText =
      histMargin !== null
        ? ` compared with ${formatPct(histMargin, 1)} in the latest historical year (FY${latestHist.fiscal_year})`
        : "";
    out.push({
      title: "Terminal Margin Assumption",
      severity: histMargin !== null && lastMargin > histMargin + 0.01 ? "positive" : "neutral",
      summary: `Explicit forecast ends at an implied EBIT margin of ${formatPct(lastMargin, 1)} in FY${lastYr}${compText}.`,
    });
  }

  return out;
}

export function buildValuationInsight(
  currentPrice: number | null,
  baseTarget: number | null,
  bearTarget: number | null,
  bullTarget: number | null,
  method: string,
  currency = "USD",
): AnalyticalInsight | null {
  if (baseTarget === null) return null;
  const upside = currentPrice && currentPrice > 0 ? (baseTarget - currentPrice) / currentPrice : null;
  const sev: AnalyticalInsight["severity"] =
    upside === null ? "neutral" : upside >= 0.1 ? "positive" : upside <= -0.1 ? "caution" : "neutral";
  const rangeText =
    bearTarget !== null && bullTarget !== null
      ? ` Scenario range spans ${formatCurrency(bearTarget, currency)} (Bear) to ${formatCurrency(bullTarget, currency)} (Bull).`
      : "";
  const upsideText =
    upside !== null && currentPrice !== null
      ? ` vs. current price of ${formatCurrency(currentPrice, currency)} (${formatPct(upside, 1, true)})`
      : "";
  return {
    title: `${method} Valuation Synthesis`,
    severity: sev,
    summary: `Base-case intrinsic value is ${formatCurrency(baseTarget, currency)}/sh${upsideText}.${rangeText}`,
  };
}
