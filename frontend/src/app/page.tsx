"use client";

import React, { useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Search, ArrowRight, Play, RefreshCw, Terminal, CheckCircle2, AlertCircle } from "lucide-react";
import type { CompanyListItem } from "@/lib/types";
import { fetchCompanies, pollResearchJob, triggerResearchRun } from "@/lib/api";
import { formatCurrency } from "@/lib/format";
import { ConclusionBadge, StatusBadge } from "@/components/Badges";

export default function HomePage() {
  const router = useRouter();
  const [companies, setCompanies] = useState<CompanyListItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const [runningTicker, setRunningTicker] = useState<string | null>(null);
  const [runMessage, setRunMessage] = useState<string | null>(null);

  const loadList = async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchCompanies();
      setCompanies(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to connect to local Python API on :8000");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadList();
  }, []);

  const primaryCases = useMemo(() => companies.filter((c) => c.is_primary_case), [companies]);
  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    if (!q) return companies;
    return companies.filter(
      (c) =>
        c.ticker.toLowerCase().includes(q) ||
        c.company_name.toLowerCase().includes(q) ||
        c.archetype.toLowerCase().includes(q)
    );
  }, [companies, query]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = query.trim().toUpperCase();
    if (!q) return;
    const match = companies.find((c) => c.ticker === q || c.slug === q) || filtered[0];
    if (match) {
      router.push(`/company/${encodeURIComponent(match.ticker)}`);
    } else {
      router.push(`/company/${encodeURIComponent(q)}`);
    }
  };

  const handleRunTicker = async (ticker: string) => {
    try {
      setRunningTicker(ticker);
      setRunMessage(`Running integrated research for ${ticker}...`);
      const { job_id } = await triggerResearchRun(ticker);
      for (let i = 0; i < 60; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        const st = await pollResearchJob(job_id);
        if (st.status === "completed") {
          setRunMessage(`Completed integrated research for ${ticker}.`);
          setRunningTicker(null);
          await loadList();
          return;
        }
        if (st.status === "failed") {
          setRunMessage(`Failed for ${ticker}: ${st.error}`);
          setRunningTicker(null);
          return;
        }
      }
      setRunningTicker(null);
    } catch (e: unknown) {
      setRunMessage(e instanceof Error ? e.message : "Execution error");
      setRunningTicker(null);
    }
  };

  return (
    <main className="mx-auto max-w-7xl px-6 py-8">
      {/* Top Terminal Header */}
      <div className="mb-8 flex flex-wrap items-center justify-between gap-4 border-b border-[var(--border-subtle)] pb-5">
        <div>
          <div className="flex items-center gap-2 text-xs font-semibold uppercase tracking-widest text-[var(--accent-cyan)]">
            <Terminal className="h-4 w-4" /> Institutional Equity Research Workstation · Phases 1–10 Frozen Backend
          </div>
          <h1 className="mt-1 text-2xl font-bold tracking-tight text-[var(--text-primary)]">
            Equity Research & Valuation Platform
          </h1>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Integrated Macro Transmission · Financial Forecasting · DCF / Residual Income · Forensics · SEC NLP · Quantitative Backtesting · Thesis Monitor
          </p>
        </div>

        <div className="flex items-center gap-2 text-xs">
          {error ? (
            <span className="inline-flex items-center gap-1.5 rounded border border-rose-500/40 bg-rose-500/10 px-2.5 py-1 text-rose-300">
              <AlertCircle className="h-3.5 w-3.5" /> API Offline
            </span>
          ) : (
            <span className="inline-flex items-center gap-1.5 rounded border border-emerald-500/40 bg-emerald-500/10 px-2.5 py-1 text-emerald-300">
              <CheckCircle2 className="h-3.5 w-3.5" /> Backend Connected ({companies.length} Companies)
            </span>
          )}
        </div>
      </div>

      {/* Primary Ticker Search */}
      <section className="mb-8 rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-5">
        <form onSubmit={handleSearchSubmit} className="flex flex-col gap-3 sm:flex-row">
          <div className="relative flex-1">
            <Search className="pointer-events-none absolute left-3 top-3 h-4 w-4 text-[var(--text-muted)]" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search ticker or company name (e.g. NKE, MSFT, HINDUNILVR.NS, JPM, ADS.DE, NVDA)..."
              className="w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] py-2.5 pl-10 pr-4 text-sm text-[var(--text-primary)] outline-none focus:border-[var(--accent-blue)]"
            />
          </div>
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded bg-blue-600 px-5 py-2.5 text-sm font-semibold text-white hover:bg-blue-500"
          >
            Open Workspace <ArrowRight className="h-4 w-4" />
          </button>
        </form>
        {runMessage && <div className="mt-2 text-xs text-[var(--accent-cyan)]">{runMessage}</div>}
        {error && (
          <div className="mt-3 rounded border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
            {error}. Start the local Python API: <code>.\.venv\Scripts\python.exe -m src.api.server</code>
          </div>
        )}
      </section>

      {/* Primary 5 Validation Cases */}
      <section className="mb-8">
        <h2 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
          Primary Multi-Business-Model Coverage (Full Phase 1–10 Integrated Reports)
        </h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-5">
          {primaryCases.map((c) => (
            <div
              key={c.ticker}
              className="flex flex-col justify-between rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4 hover:border-blue-500/50"
            >
              <div>
                <div className="flex items-center justify-between">
                  <span className="font-mono text-sm font-bold text-[var(--accent-cyan)]">{c.ticker}</span>
                  <span className="text-[11px] text-[var(--text-muted)]">
                    {c.exchange} · {c.currency}
                  </span>
                </div>
                <div className="mt-1 text-sm font-semibold text-[var(--text-primary)]">{c.company_name}</div>
                <div className="mt-0.5 text-[11px] text-[var(--text-muted)]">{c.archetype}</div>
                <div className="mt-3 text-xs tabular-nums text-[var(--text-secondary)]">
                  Price: <strong className="text-[var(--text-primary)]">{formatCurrency(c.market_price, c.currency)}</strong>
                </div>
                <div className="mt-2">
                  <ConclusionBadge conclusion={c.conclusion} />
                </div>
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-[var(--border-subtle)] pt-3">
                <Link
                  href={`/company/${encodeURIComponent(c.ticker)}`}
                  className="text-xs font-semibold text-blue-400 hover:underline"
                >
                  Open Research →
                </Link>
                <button
                  onClick={() => handleRunTicker(c.ticker)}
                  disabled={runningTicker === c.ticker}
                  title="Re-run Phase 10 integrated research"
                  className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-1 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                >
                  {runningTicker === c.ticker ? (
                    <RefreshCw className="h-3.5 w-3.5 animate-spin" />
                  ) : (
                    <Play className="h-3.5 w-3.5" />
                  )}
                </button>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Full Universe Table */}
      <section>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Supported Universe Directory ({filtered.length} companies)
          </h2>
          {loading && <span className="text-xs text-[var(--text-muted)]">Loading...</span>}
        </div>
        <div className="overflow-x-auto rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)]">
          <table className="w-full border-collapse text-left text-xs">
            <thead>
              <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
                <th className="px-3 py-2">Ticker</th>
                <th className="px-3 py-2">Company</th>
                <th className="px-3 py-2">Sector / Archetype</th>
                <th className="px-3 py-2">Currency</th>
                <th className="px-3 py-2">Report Status</th>
                <th className="px-3 py-2">Conclusion</th>
                <th className="px-3 py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[var(--border-subtle)]">
              {filtered.map((c) => (
                <tr key={c.ticker} className="hover:bg-[var(--bg-elevated)]/60">
                  <td className="px-3 py-2 font-mono font-semibold text-[var(--accent-cyan)]">
                    <Link href={`/company/${encodeURIComponent(c.ticker)}`} className="hover:underline">
                      {c.ticker}
                    </Link>
                  </td>
                  <td className="px-3 py-2 font-medium">{c.company_name}</td>
                  <td className="px-3 py-2 text-[var(--text-secondary)]">{c.archetype}</td>
                  <td className="px-3 py-2">{c.currency}</td>
                  <td className="px-3 py-2">
                    <StatusBadge status={c.has_integrated_report ? "available_validated" : "missing"} />
                  </td>
                  <td className="px-3 py-2">{c.conclusion || "Not generated (Forensics/Market available)"}</td>
                  <td className="px-3 py-2 text-right">
                    <div className="inline-flex items-center gap-2">
                      <button
                        onClick={() => handleRunTicker(c.ticker)}
                        disabled={runningTicker === c.ticker}
                        className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-1 text-[11px] hover:border-blue-500/50"
                      >
                        {runningTicker === c.ticker ? "Running..." : c.has_integrated_report ? "Refresh" : "Generate"}
                      </button>
                      <Link
                        href={`/company/${encodeURIComponent(c.ticker)}`}
                        className="rounded bg-blue-600/20 px-2 py-1 text-[11px] font-semibold text-blue-300 hover:bg-blue-600/30"
                      >
                        Open
                      </Link>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </main>
  );
}
