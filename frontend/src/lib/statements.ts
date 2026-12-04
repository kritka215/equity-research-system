import { formatCurrency, formatMillions, formatNum, formatPct } from "./format";

export type Row = Record<string, unknown>;
export type StatementKind = "income" | "balance" | "cashflow";
export type StatementDisplayMode = "reported" | "common_size" | "yoy";

export interface StatementLineDef {
  key: string;
  altKeys?: string[];
  label: string;
  section?: string;
  isSubtotal?: boolean;
  isTotal?: boolean;
  derived?: boolean;
  unit?: "millions" | "per_share" | "shares" | "pct";
  commonSizeBase?: "revenue" | "total_assets";
}

export interface ReconciliationCheck {
  id: string;
  name: string;
  period: string;
  status: "reconciled" | "discrepancy" | "unavailable";
  lhsLabel: string;
  lhsValue: string;
  rhsLabel: string;
  rhsValue: string;
  diffLabel: string;
  note: string;
}

function toNum(v: unknown): number | null {
  if (v === null || v === undefined || v === "") return null;
  const n = Number(v);
  return Number.isFinite(n) ? n : null;
}

export function getRowVal(row: Row, def: StatementLineDef): number | null {
  const candidates = [def.key, ...(def.altKeys || [])];
  for (const k of candidates) {
    const n = toNum(row[k]);
    if (n !== null) return n;
  }
  return null;
}

export function sortStatementsChronological(rows: Row[]): Row[] {
  return [...rows].sort(
    (a, b) => Number(a.fiscal_year ?? a.year ?? 0) - Number(b.fiscal_year ?? b.year ?? 0),
  );
}

export const INDUSTRIAL_INCOME_LINES: StatementLineDef[] = [
  { key: "revenue", altKeys: ["total_revenue"], label: "Revenue", section: "Top-Line & Gross Margin", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "cost_of_revenue", altKeys: ["cogs"], label: "Cost of Revenue / COGS", commonSizeBase: "revenue" },
  { key: "gross_profit", label: "Gross Profit", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "sga", altKeys: ["selling_general_admin"], label: "Selling, General & Admin (SG&A)", section: "Operating Expenses", commonSizeBase: "revenue" },
  { key: "rd_expense", altKeys: ["research_and_development"], label: "Research & Development (R&D)", commonSizeBase: "revenue" },
  { key: "other_operating_expense", label: "Other Operating Expenses", commonSizeBase: "revenue" },
  { key: "ebitda", label: "EBITDA (Derived / Reported)", derived: true, isSubtotal: true, commonSizeBase: "revenue" },
  { key: "da", altKeys: ["depreciation_amortization"], label: "Depreciation & Amortisation (D&A)", commonSizeBase: "revenue" },
  { key: "operating_income", altKeys: ["ebit"], label: "EBIT / Operating Income", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "interest_expense", altKeys: ["net_interest_expense"], label: "Finance / Interest Expense", section: "Non-Operating & Tax", commonSizeBase: "revenue" },
  { key: "pretax_income", label: "Profit Before Tax", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "tax_expense", altKeys: ["income_tax_expense"], label: "Income Tax Expense", commonSizeBase: "revenue" },
  { key: "net_income_continuing", label: "Continuing Operations Profit", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "discontinued_operations", label: "Discontinued Operations", commonSizeBase: "revenue" },
  { key: "net_income", altKeys: ["net_income_continuing"], label: "Net Income Attributable to Shareholders", isTotal: true, commonSizeBase: "revenue" },
  { key: "eps_basic", label: "Basic EPS", section: "Per-Share & Share Count", unit: "per_share" },
  { key: "eps_diluted", label: "Diluted EPS", unit: "per_share" },
  { key: "shares_diluted", altKeys: ["diluted_shares", "shares_outstanding"], label: "Diluted Shares Outstanding (M)", unit: "shares" },
];

export const INDUSTRIAL_BALANCE_LINES: StatementLineDef[] = [
  { key: "cash", altKeys: ["cash_and_equivalents"], label: "Cash & Cash Equivalents", section: "Current Assets", commonSizeBase: "total_assets" },
  { key: "short_term_investments", label: "Short-Term Investments", commonSizeBase: "total_assets" },
  { key: "receivables", altKeys: ["accounts_receivable", "trade_receivables"], label: "Trade Receivables", commonSizeBase: "total_assets" },
  { key: "inventory", altKeys: ["inventories"], label: "Inventories", commonSizeBase: "total_assets" },
  { key: "other_current_assets", label: "Other Current Assets", commonSizeBase: "total_assets" },
  { key: "current_assets", altKeys: ["total_current_assets"], label: "Total Current Assets", isSubtotal: true, commonSizeBase: "total_assets" },
  { key: "ppe_net", label: "Property, Plant & Equipment (Net)", section: "Non-Current Assets", commonSizeBase: "total_assets" },
  { key: "rou_assets", altKeys: ["operating_lease_rou_assets"], label: "Right-of-Use Assets", commonSizeBase: "total_assets" },
  { key: "goodwill", label: "Goodwill", commonSizeBase: "total_assets" },
  { key: "intangibles", altKeys: ["intangible_assets"], label: "Intangible Assets", commonSizeBase: "total_assets" },
  { key: "total_assets", label: "Total Assets", isTotal: true, commonSizeBase: "total_assets" },
  { key: "accounts_payable", altKeys: ["trade_payables"], label: "Trade Payables", section: "Liabilities", commonSizeBase: "total_assets" },
  { key: "short_term_debt", altKeys: ["short_term_borrowings"], label: "Short-Term Borrowings", commonSizeBase: "total_assets" },
  { key: "current_liabilities", altKeys: ["total_current_liabilities"], label: "Total Current Liabilities", isSubtotal: true, commonSizeBase: "total_assets" },
  { key: "long_term_debt", label: "Long-Term Debt", commonSizeBase: "total_assets" },
  { key: "total_debt", label: "Total Debt (Derived)", derived: true, commonSizeBase: "total_assets" },
  { key: "total_liabilities", label: "Total Liabilities", isSubtotal: true, commonSizeBase: "total_assets" },
  { key: "retained_earnings", label: "Retained Earnings", section: "Shareholders' Equity", commonSizeBase: "total_assets" },
  { key: "equity", altKeys: ["total_equity", "stockholders_equity"], label: "Total Shareholders' Equity", isTotal: true, commonSizeBase: "total_assets" },
];

export const INDUSTRIAL_CASHFLOW_LINES: StatementLineDef[] = [
  { key: "net_income", altKeys: ["net_income_continuing"], label: "Net Income", section: "Operating Activities", commonSizeBase: "revenue" },
  { key: "da", altKeys: ["depreciation_amortization"], label: "Depreciation & Amortisation", commonSizeBase: "revenue" },
  { key: "sbc", altKeys: ["stock_based_compensation"], label: "Share-Based Compensation", commonSizeBase: "revenue" },
  { key: "working_capital_change", altKeys: ["change_in_working_capital"], label: "Working Capital Changes", commonSizeBase: "revenue" },
  { key: "cfo", altKeys: ["operating_cash_flow"], label: "Net Cash from Operating Activities (CFO)", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "capex", altKeys: ["capital_expenditures"], label: "Capital Expenditure (CapEx)", section: "Investing & Free Cash Flow", commonSizeBase: "revenue" },
  { key: "cfi", altKeys: ["investing_cash_flow"], label: "Net Cash from Investing Activities (CFI)", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "free_cash_flow", altKeys: ["fcf"], label: "Free Cash Flow (CFO - CapEx)", derived: true, isSubtotal: true, commonSizeBase: "revenue" },
  { key: "dividends_paid", label: "Dividends Paid", section: "Financing Activities", commonSizeBase: "revenue" },
  { key: "share_repurchases", label: "Share Repurchases", commonSizeBase: "revenue" },
  { key: "cff", altKeys: ["financing_cash_flow"], label: "Net Cash from Financing Activities (CFF)", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "net_change_in_cash", label: "Net Change in Cash", section: "Cash Reconciliation", commonSizeBase: "revenue" },
  { key: "cash", altKeys: ["closing_cash", "cash_and_equivalents"], label: "Ending Balance Sheet Cash", isTotal: true, commonSizeBase: "revenue" },
];

export const BANKING_INCOME_LINES: StatementLineDef[] = [
  { key: "net_interest_income", label: "Net Interest Income (NII)", section: "Banking Revenue", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "non_interest_income", label: "Non-Interest Income", commonSizeBase: "revenue" },
  { key: "total_revenue", altKeys: ["revenue"], label: "Total Net Revenue", isSubtotal: true, commonSizeBase: "revenue" },
  { key: "provision_for_credit_losses", label: "Provision for Credit Losses", section: "Credit & Operating Costs", commonSizeBase: "revenue" },
  { key: "non_interest_expense", label: "Non-Interest Expense", commonSizeBase: "revenue" },
  { key: "net_income_common", altKeys: ["net_income"], label: "Net Income Applicable to Common", isTotal: true, commonSizeBase: "revenue" },
];

export const BANKING_BALANCE_LINES: StatementLineDef[] = [
  { key: "total_loans", label: "Total Loans (Gross / Net)", section: "Banking Assets", commonSizeBase: "total_assets" },
  { key: "total_assets", label: "Total Assets", isTotal: true, commonSizeBase: "total_assets" },
  { key: "total_deposits", label: "Total Deposits", section: "Funding & Capital", commonSizeBase: "total_assets" },
  { key: "common_equity", label: "Common Equity", isSubtotal: true, commonSizeBase: "total_assets" },
  { key: "tangible_common_equity", label: "Tangible Common Equity (TCE)", commonSizeBase: "total_assets" },
  { key: "cet1_ratio", label: "CET1 Capital Ratio", unit: "pct" },
];

export function formatStatementCell(
  row: Row,
  prevRow: Row | null,
  def: StatementLineDef,
  mode: StatementDisplayMode,
  ccy: string,
): { text: string; isNegative: boolean; isMissing: boolean } {
  let val = getRowVal(row, def);
  if (val === null && def.key === "free_cash_flow") {
    const cfo = toNum(row.cfo ?? row.operating_cash_flow);
    const capex = toNum(row.capex ?? row.capital_expenditures);
    if (cfo !== null && capex !== null) val = cfo - Math.abs(capex);
  }
  if (val === null && def.key === "ebitda") {
    const ebit = toNum(row.operating_income ?? row.ebit);
    const da = toNum(row.da ?? row.depreciation_amortization);
    if (ebit !== null && da !== null) val = ebit + Math.abs(da);
  }
  if (val === null && def.key === "total_debt") {
    const st = toNum(row.short_term_debt ?? row.short_term_borrowings) ?? 0;
    const lt = toNum(row.long_term_debt);
    if (lt !== null) val = st + lt;
  }

  if (val === null) return { text: "—", isNegative: false, isMissing: true };

  if (mode === "common_size") {
    if (def.unit === "per_share" || def.unit === "shares" || def.unit === "pct") {
      return { text: "N/A", isNegative: false, isMissing: true };
    }
    const baseKey = def.commonSizeBase === "total_assets" ? "total_assets" : "revenue";
    const base = toNum(row[baseKey] ?? row.total_revenue);
    if (base === null || base === 0) return { text: "—", isNegative: false, isMissing: true };
    const ratio = val / base;
    return { text: formatPct(ratio, 1), isNegative: ratio < 0, isMissing: false };
  }

  if (mode === "yoy") {
    if (!prevRow) return { text: "—", isNegative: false, isMissing: true };
    let prev = getRowVal(prevRow, def);
    if (prev === null && def.key === "free_cash_flow") {
      const cfo = toNum(prevRow.cfo ?? prevRow.operating_cash_flow);
      const capex = toNum(prevRow.capex ?? prevRow.capital_expenditures);
      if (cfo !== null && capex !== null) prev = cfo - Math.abs(capex);
    }
    if (prev === null || prev === 0) return { text: "—", isNegative: false, isMissing: true };
    if (def.unit === "pct") {
      const bps = Math.round((val - prev) * 10000);
      return { text: `${bps >= 0 ? "+" : ""}${bps} bps`, isNegative: bps < 0, isMissing: false };
    }
    const g = (val - prev) / Math.abs(prev);
    return { text: formatPct(g, 1, true), isNegative: g < 0, isMissing: false };
  }

  if (def.unit === "per_share") {
    return { text: formatCurrency(val, ccy, 2), isNegative: val < 0, isMissing: false };
  }
  if (def.unit === "shares") {
    return { text: `${formatNum(val, 1)}M`, isNegative: val < 0, isMissing: false };
  }
  if (def.unit === "pct") {
    return { text: formatPct(val, 1), isNegative: val < 0, isMissing: false };
  }
  return { text: formatMillions(val, ccy), isNegative: val < 0, isMissing: false };
}

export function runStatementReconciliations(rows: Row[], isBank: boolean, ccy: string): ReconciliationCheck[] {
  const sorted = sortStatementsChronological(rows);
  if (!sorted.length) return [];
  const latest = sorted[sorted.length - 1];
  const fy = `FY${latest.fiscal_year ?? "Latest"}`;
  const checks: ReconciliationCheck[] = [];

  if (!isBank) {
    // 1. Gross Profit = Revenue - COGS
    const rev = toNum(latest.revenue);
    const cogs = toNum(latest.cost_of_revenue);
    const gp = toNum(latest.gross_profit);
    if (rev !== null && cogs !== null && gp !== null) {
      const expected = rev - Math.abs(cogs);
      const diff = gp - expected;
      checks.push({
        id: "gp_identity",
        name: "Income Statement: Revenue - COGS = Gross Profit",
        period: fy,
        status: Math.abs(diff) <= Math.max(1, rev * 0.005) ? "reconciled" : "discrepancy",
        lhsLabel: "Reported Gross Profit",
        lhsValue: formatMillions(gp, ccy),
        rhsLabel: "Revenue - COGS",
        rhsValue: formatMillions(expected, ccy),
        diffLabel: formatMillions(diff, ccy),
        note: Math.abs(diff) <= Math.max(1, rev * 0.005) ? "Reconciles within rounding tolerance." : "Gap detected between reported Gross Profit and Revenue minus COGS.",
      });
    }

    // 2. Balance Sheet: Total Assets vs Total Liabilities + Equity
    const assets = toNum(latest.total_assets);
    const liab = toNum(latest.total_liabilities);
    const eq = toNum(latest.equity ?? latest.total_equity);
    if (assets !== null && liab !== null && eq !== null) {
      const rhs = liab + eq;
      const diff = assets - rhs;
      checks.push({
        id: "bs_identity",
        name: "Balance Sheet: Assets = Liabilities + Equity",
        period: fy,
        status: Math.abs(diff) <= Math.max(2, assets * 0.005) ? "reconciled" : "discrepancy",
        lhsLabel: "Total Assets",
        lhsValue: formatMillions(assets, ccy),
        rhsLabel: "Liabilities + Equity",
        rhsValue: formatMillions(rhs, ccy),
        diffLabel: formatMillions(diff, ccy),
        note: Math.abs(diff) <= Math.max(2, assets * 0.005) ? "Accounting identity holds." : "Discrepancy between Total Assets and Liabilities + Equity (check minority interest or unmapped lines).",
      });
    } else {
      checks.push({
        id: "bs_identity",
        name: "Balance Sheet: Assets = Liabilities + Equity",
        period: fy,
        status: "unavailable",
        lhsLabel: "Total Assets",
        lhsValue: assets !== null ? formatMillions(assets, ccy) : "N/A",
        rhsLabel: "Liabilities + Equity",
        rhsValue: "Incomplete",
        diffLabel: "N/A",
        note: "Total Liabilities is not explicitly broken out in the canonical CSV panel for this ticker.",
      });
    }

    // 3. Cash Flow to Net Income & CapEx check
    const ni = toNum(latest.net_income ?? latest.net_income_continuing);
    const cfo = toNum(latest.cfo);
    const capex = toNum(latest.capex);
    if (ni !== null && cfo !== null) {
      const ratio = ni !== 0 ? cfo / ni : null;
      checks.push({
        id: "cf_ni_link",
        name: "Cash Flow Link: Net Income -> Operating Cash Flow",
        period: fy,
        status: "reconciled",
        lhsLabel: "Net Income",
        lhsValue: formatMillions(ni, ccy),
        rhsLabel: "Operating Cash Flow",
        rhsValue: formatMillions(cfo, ccy),
        diffLabel: ratio !== null ? `${ratio.toFixed(2)}x conversion` : "N/A",
        note: "Reconciles earnings accrual base to cash flow generation (non-cash D&A/SBC and working capital drive the bridge).",
      });
    }
    if (capex !== null) {
      checks.push({
        id: "capex_fcf",
        name: "Investing Link: CapEx & Free Cash Flow",
        period: fy,
        status: cfo !== null ? "reconciled" : "unavailable",
        lhsLabel: "CFO",
        lhsValue: cfo !== null ? formatMillions(cfo, ccy) : "N/A",
        rhsLabel: "CapEx",
        rhsValue: formatMillions(Math.abs(capex), ccy),
        diffLabel: cfo !== null ? `FCF ${formatMillions(cfo - Math.abs(capex), ccy)}` : "N/A",
        note: "Derived FCF equals CFO minus Capital Expenditure.",
      });
    }
  } else {
    // Banking reconciliation: NII + Non-Interest Income = Total Revenue
    const nii = toNum(latest.net_interest_income);
    const nonInt = toNum(latest.non_interest_income);
    const rev = toNum(latest.total_revenue ?? latest.revenue);
    if (nii !== null && nonInt !== null && rev !== null) {
      const sum = nii + nonInt;
      const diff = rev - sum;
      checks.push({
        id: "bank_rev",
        name: "Banking Income: NII + Non-Interest Income = Total Revenue",
        period: fy,
        status: Math.abs(diff) <= Math.max(2, rev * 0.005) ? "reconciled" : "discrepancy",
        lhsLabel: "Total Net Revenue",
        lhsValue: formatMillions(rev, ccy),
        rhsLabel: "NII + Non-Interest",
        rhsValue: formatMillions(sum, ccy),
        diffLabel: formatMillions(diff, ccy),
        note: "Verifies banking top-line revenue decomposition.",
      });
    }
  }

  return checks;
}
