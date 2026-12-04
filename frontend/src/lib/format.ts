export function currencySymbol(currency?: string | null): string {
  const c = (currency || "USD").toUpperCase();
  if (c === "INR") return "₹";
  if (c === "EUR") return "€";
  if (c === "GBP") return "£";
  return "$";
}

export function formatCurrency(val: unknown, currency = "USD", decimals = 2): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return "N/A";
  const sym = currencySymbol(currency);
  const abs = Math.abs(num).toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
  return num < 0 ? `-${sym}${abs}` : `${sym}${abs}`;
}

export function formatMillions(val: unknown, currency = "USD"): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return "N/A";
  const sym = currencySymbol(currency);
  const formatted = Math.abs(num).toLocaleString("en-US", {
    minimumFractionDigits: 1,
    maximumFractionDigits: 1,
  });
  return `${num < 0 ? "-" : ""}${sym}${formatted}M`;
}

export function formatPct(val: unknown, decimals = 2, signed = false): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return "N/A";
  const pct = (num * 100).toFixed(decimals);
  return `${signed && num > 0 ? "+" : ""}${pct}%`;
}

export function formatNum(val: unknown, decimals = 2): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return "N/A";
  return num.toLocaleString("en-US", {
    minimumFractionDigits: decimals,
    maximumFractionDigits: decimals,
  });
}

export function formatMultiple(val: unknown, decimals = 2): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return "N/A";
  return `${num.toFixed(decimals)}x`;
}

export function formatDays(val: unknown, decimals = 1): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return "N/A";
  return `${num.toFixed(decimals)} days`;
}

const PCT_KEYS = new Set([
  "gross_margin",
  "ebit_margin",
  "ebitda_margin",
  "net_margin",
  "sga_pct_revenue",
  "roa",
  "roe",
  "roic",
  "liabilities_to_assets",
  "fcf_margin",
  "capex_to_cfo",
  "revenue_growth",
  "net_income_growth",
  "ebit_growth",
  "eps_growth",
  "cfo_growth",
  "fcf_growth",
  "wacc",
  "terminal_growth",
  "terminal_g",
  "growth",
  "upside_pct",
  "nim_on_avg_assets",
  "nii_to_avg_loans",
  "cost_to_income_ratio",
  "provision_to_loans",
  "loans_to_deposits",
  "allowance_to_gross_loans",
  "cet1_ratio",
  "tier1_ratio",
  "effective_tax_rate",
  "tax_rate",
  "capex_pct_revenue",
  "dupont_net_margin",
  "dupont_roe",
  "roe_3step",
  "roe_5step",
  "roe_direct",
  "cost_of_equity",
  "dividend_yield",
  "reinvestment_rate",
  "tv_share",
  "terminal_value_share",
  "probability",
  "rf",
  "erp",
  "ke",
  "gm_5y_mean",
  "gm_5y_std",
  "fy25_gross_margin",
  "fy25_sga_pct_rev",
  "fy25_ebit_margin",
  "group_sample_share",
  "tracked_universe_share",
  "third_party_tam_share",
  "apparel_share_of_retail",
  "rsccas_yoy_pct",
  "rsafs_yoy_pct",
  "pce_yoy_pct",
  "cpi_yoy_pct",
]);

const MULTIPLE_KEYS = new Set([
  "asset_turnover",
  "inventory_turnover",
  "receivables_turnover",
  "current_ratio",
  "quick_ratio",
  "cash_ratio",
  "debt_to_equity",
  "net_debt_to_ebitda",
  "interest_coverage",
  "cfo_to_net_income",
  "dupont_asset_turnover",
  "dupont_equity_multiplier",
  "equity_multiplier",
  "tax_burden",
  "interest_burden",
  "ev_to_ebitda",
  "ev_to_ebit",
  "ev_to_revenue",
  "pe_ratio",
  "pb_ratio",
  "p_to_fcf",
  "accruals_ratio",
]);

const DAYS_KEYS = new Set([
  "dio",
  "dso",
  "dpo",
  "ccc",
  "days_inventory_outstanding",
  "days_sales_outstanding",
  "days_payables_outstanding",
  "cash_conversion_cycle",
  "fy25_dio_days",
  "dio_5y_mean",
]);

const PER_SHARE_KEYS = new Set([
  "eps",
  "eps_diluted",
  "eps_basic",
  "dps",
  "book_value_per_share",
  "intrinsic_value_per_share",
  "current_price",
  "implied_share_price",
  "share_price",
]);

const INTEGER_KEYS = new Set([
  "fiscal_year",
  "fiscal_years",
  "year",
  "forecast_year",
  "supporting_count",
  "contradicting_count",
  "neutral_count",
  "report_version",
  "thesis_version",
  "total_evidence",
  "total_assumptions",
  "rows",
  "cik",
  "count",
  "n_segments",
  "n_obs",
  "n_fy_obs",
]);

export type MetricUnitKind = "pct" | "multiple" | "days" | "per_share" | "integer" | "number" | "cents_lb" | "usd_bbl" | "millions";

export function inferMetricUnit(key: string): MetricUnitKind {
  const k = key.toLowerCase().trim();
  if (k === "cotton_usd_cents_lb") return "cents_lb";
  if (k === "wti_oil_usd_bbl") return "usd_bbl";
  if (INTEGER_KEYS.has(k) || k.endsWith("_count") || k.endsWith("_version")) return "integer";
  if (k.includes("beta") || k === "shares_m" || k.includes("shares") || k.includes("recon_error") || k.includes("_hhi")) return "number";
  if (DAYS_KEYS.has(k) || k.endsWith("_days")) return "days";
  if (MULTIPLE_KEYS.has(k)) return "multiple";
  if (PER_SHARE_KEYS.has(k)) return "per_share";
  if (
    PCT_KEYS.has(k) ||
    k.includes("_margin") ||
    k.includes("_growth") ||
    k.endsWith("_pct") ||
    k.endsWith("_pct_revenue") ||
    k.endsWith("_share")
  ) {
    return "pct";
  }
  return "millions";
}

export function formatMetricByKey(
  key: string,
  val: unknown,
  currency = "USD",
  explicitKind?: MetricUnitKind,
): string {
  const kind = explicitKind || inferMetricUnit(key);
  if (kind === "integer") {
    if (val === null || val === undefined || val === "") return "N/A";
    const num = Number(val);
    if (!Number.isFinite(num)) return String(val);
    if (key.toLowerCase().includes("fiscal_year") || key.toLowerCase() === "year") {
      return `FY${Math.round(num)}`;
    }
    return String(Math.round(num));
  }
  if (kind === "cents_lb") {
    const num = Number(val);
    return Number.isFinite(num) ? `${num.toFixed(1)}¢/lb` : "N/A";
  }
  if (kind === "usd_bbl") {
    const num = Number(val);
    return Number.isFinite(num) ? `$${num.toFixed(2)}/bbl` : "N/A";
  }
  if (kind === "number") {
    if (key.toLowerCase().includes("recon_error")) {
      const n = Number(val);
      if (!Number.isFinite(n)) return "N/A";
      return Math.abs(n) < 1e-9 ? "0.0000 (Reconciled)" : n.toFixed(6);
    }
    if (key.toLowerCase().includes("_hhi")) {
      return formatNum(val, 1);
    }
    return formatNum(val, 2);
  }
  if (kind === "pct") return formatPct(val, 1);
  if (kind === "multiple") return formatMultiple(val, 2);
  if (kind === "days") return formatDays(val, 1);
  if (kind === "per_share") return formatCurrency(val, currency, 2);
  return formatMillions(val, currency);
}

const KEY_LABELS: Record<string, string> = {
  gross_margin: "Gross Margin",
  ebit_margin: "EBIT Margin",
  ebitda_margin: "EBITDA Margin",
  net_margin: "Net Margin",
  sga_pct_revenue: "SG&A % Revenue",
  roa: "Return on Assets (ROA)",
  roe: "Return on Equity (ROE)",
  roic: "Return on Invested Capital (ROIC)",
  fcf_margin: "Free Cash Flow Margin",
  capex_to_cfo: "CapEx / Operating Cash Flow",
  cfo_to_net_income: "CFO / Net Income (Cash Conversion)",
  current_ratio: "Current Ratio",
  quick_ratio: "Quick Ratio",
  cash_ratio: "Cash Ratio",
  debt_to_equity: "Debt / Equity",
  net_debt_to_ebitda: "Net Debt / EBITDA",
  interest_coverage: "Interest Coverage",
  liabilities_to_assets: "Total Liabilities / Assets",
  asset_turnover: "Asset Turnover",
  inventory_turnover: "Inventory Turnover",
  receivables_turnover: "Receivables Turnover",
  dio: "Days Inventory Outstanding (DIO)",
  dso: "Days Sales Outstanding (DSO)",
  dpo: "Days Payables Outstanding (DPO)",
  ccc: "Cash Conversion Cycle (CCC)",
  nim_on_avg_assets: "Net Interest Margin (Avg Assets)",
  nii_to_avg_loans: "NII / Avg Loans",
  cost_to_income_ratio: "Cost-to-Income Ratio",
  provision_to_loans: "Provision / Loans",
  loans_to_deposits: "Loans / Deposits",
  allowance_to_gross_loans: "Allowance / Gross Loans",
  cet1_ratio: "CET1 Capital Ratio",
};

export function humanizeMetricKey(key: string): string {
  const k = key.toLowerCase().trim();
  if (k === "unnamed: 0" || k === "unnamed_0") return "Item / Scenario";
  if (KEY_LABELS[k]) return KEY_LABELS[k];
  return key
    .replace(/^\d+_/, "")
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

const KNOWN_LABEL_MAP: Record<string, string> = {
  consumer_retail: "Consumer Retail",
  dcf_fcff_and_comps: "DCF (FCFF) & Comps",
  residual_income_banking: "Residual Income (Banking)",
  us_gaap: "US GAAP",
  us_gaap_bank: "US GAAP (Banking)",
  ifrs: "IFRS",
  ind_as: "Ind AS",
  supply_chain_manufacturing: "Supply Chain & Manufacturing",
  financial_banking: "Financials & Banking",
  consumer_staples: "Consumer Staples",
  information_technology: "Information Technology",
  available_validated: "PASS",
  available_with_caveats: "PROVISIONAL",
  specialist_premium: "Specialist Premium",
  direct_global: "Direct Global",
  adjacent_outdoor: "Adjacent Outdoor",
  athletic_sportswear: "Athletic Sportswear",
  technology_software: "Technology & Software",
  consumer_staples_fmcg: "Consumer Staples (FMCG)",
  subject: "Subject",
};

export function sanitizeLabel(raw: string | null | undefined): string {
  if (!raw) return "N/A";
  const norm = raw.trim().toLowerCase();
  if (KNOWN_LABEL_MAP[norm]) return KNOWN_LABEL_MAP[norm];
  return raw
    .trim()
    .replace(/_/g, " ")
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

export function sanitizeEmbeddedTokens(text: string | null | undefined): string {
  if (!text) return "";
  return text.replace(/\b[a-z]{2,}(?:_[a-z0-9]+)+\b/g, (match) => sanitizeLabel(match));
}

export function currencyMillionsHeader(currency?: string | null): string {
  return `(${currencySymbol(currency)}M)`;
}
