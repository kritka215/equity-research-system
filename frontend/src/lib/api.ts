import type { CompanyBundle, CompanyListItem } from "./types";

const API_BASE = "";

export async function fetchCompanies(): Promise<CompanyListItem[]> {
  const res = await fetch(`${API_BASE}/api/companies`, { cache: "no-store" });
  if (!res.ok) throw new Error(`Failed to fetch companies (${res.status})`);
  const data = await res.json();
  return data.companies || [];
}

export async function fetchCompanyBundle(ticker: string): Promise<CompanyBundle> {
  const res = await fetch(`${API_BASE}/api/company/${encodeURIComponent(ticker)}/bundle`, {
    cache: "no-store",
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.error || `Failed to load ticker ${ticker} (${res.status})`);
  }
  return res.json();
}

export async function triggerResearchRun(ticker: string): Promise<{ job_id: string; status: string }> {
  const res = await fetch(`${API_BASE}/api/company/${encodeURIComponent(ticker)}/run`, {
    method: "POST",
  });
  if (!res.ok) throw new Error(`Failed to start research run (${res.status})`);
  return res.json();
}

export async function pollResearchJob(jobId: string): Promise<{ status: string; error?: string }> {
  const res = await fetch(`${API_BASE}/api/jobs/${encodeURIComponent(jobId)}`, {
    cache: "no-store",
  });
  if (!res.ok) throw new Error(`Job status check failed (${res.status})`);
  return res.json();
}

export async function runMacroShock(
  ticker: string,
  macroCode: string,
  shockBps: number
): Promise<{
  macro_code: string;
  shock_bps: number;
  base_discount_rate?: number;
  shocked_discount_rate?: number;
  base_value?: number;
  shocked_value?: number;
  delta_pct?: number;
}> {
  const res = await fetch(`${API_BASE}/api/company/${encodeURIComponent(ticker)}/macro-shock`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ macro_code: macroCode, shock_bps: shockBps }),
  });
  if (!res.ok) throw new Error(`Macro shock failed (${res.status})`);
  return res.json();
}

export function getPdfUrl(ticker: string): string {
  return `${API_BASE}/api/company/${encodeURIComponent(ticker)}/pdf`;
}
