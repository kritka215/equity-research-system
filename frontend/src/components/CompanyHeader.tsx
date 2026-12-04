"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { AlertTriangle, ArrowLeft, Moon, Play, RefreshCw, Search, Sun } from "lucide-react";
import type { CompanyBundle } from "@/lib/types";
import { currencySymbol, formatCurrency, sanitizeLabel } from "@/lib/format";
import { ConclusionBadge } from "./Badges";
import { pollResearchJob, triggerResearchRun } from "@/lib/api";

const QUICK_UNIVERSE = [
  { ticker: "NKE", name: "NIKE, Inc." },
  { ticker: "MSFT", name: "Microsoft Corporation" },
  { ticker: "HINDUNILVR.NS", name: "Hindustan Unilever Ltd" },
  { ticker: "JPM", name: "JPMorgan Chase & Co." },
  { ticker: "ADS.DE", name: "adidas AG" },
];

export function CompanyHeader({
  bundle,
  onRefreshed,
}: {
  bundle: CompanyBundle;
  onRefreshed: () => void;
}) {
  const router = useRouter();
  const snap = bundle.phase10.company_snapshot;
  const thesis = bundle.phase10.investment_thesis;
  const valGate = bundle.phase10.research_report?.metadata?.data_quality_gate?.valuation_outputs;
  const ccy = snap?.reporting_currency || "USD";
  const isBank = snap?.archetype === "banking";

  const hist = isBank
    ? bundle.financials.jpm_banking_history || []
    : bundle.financials.canonical_annual_history || [];
  const latestFy = hist.length > 0 ? hist[hist.length - 1]?.fiscal_year : null;

  const [running, setRunning] = useState(false);
  const [jobMsg, setJobMsg] = useState<string | null>(null);
  const [dark, setDark] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const searchRef = useRef<HTMLInputElement>(null);

  const isProvisional =
    valGate?.status === "available_with_caveats" ||
    bundle.slug === "ADS" ||
    bundle.slug === "HINDUNILVR";

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        searchRef.current?.focus();
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, []);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const q = searchQuery.trim().toUpperCase();
    if (!q) return;
    const match = QUICK_UNIVERSE.find(
      (c) => c.ticker.toUpperCase() === q || c.name.toUpperCase().includes(q),
    );
    setSearchFocused(false);
    setSearchQuery("");
    router.push(`/company/${encodeURIComponent(match ? match.ticker : q)}`);
  };

  const handleRerun = async () => {
    try {
      setRunning(true);
      setJobMsg("Executing pipeline...");
      const { job_id } = await triggerResearchRun(bundle.ticker);
      for (let i = 0; i < 60; i++) {
        await new Promise((r) => setTimeout(r, 1000));
        const st = await pollResearchJob(job_id);
        if (st.status === "completed") {
          setJobMsg("Completed");
          setRunning(false);
          onRefreshed();
          return;
        }
        if (st.status === "failed") {
          setJobMsg(`Failed: ${st.error || "Unknown error"}`);
          setRunning(false);
          return;
        }
      }
      setJobMsg("Timed out waiting for job");
      setRunning(false);
    } catch (e: unknown) {
      setJobMsg(e instanceof Error ? e.message : "Run failed");
      setRunning(false);
    }
  };

  const toggleTheme = () => {
    const next = !dark;
    setDark(next);
    if (typeof document !== "undefined") {
      document.documentElement.classList.toggle("theme-dark", next);
    }
  };

  const conclusion = thesis?.conclusion || "Requires further evidence";
  const cLower = conclusion.toLowerCase();
  const stanceLabel = cLower.includes("unattractive")
    ? "AVOID"
    : cLower === "attractive"
    ? "BUY"
    : cLower.includes("insufficient")
    ? "REVIEW"
    : "WATCHLIST";
  const stanceBadgeCls =
    stanceLabel === "BUY"
      ? "bg-emerald-700 text-white"
      : stanceLabel === "AVOID"
      ? "bg-rose-700 text-white"
      : stanceLabel === "REVIEW"
      ? "bg-amber-700 text-white"
      : "bg-slate-900 text-white";
  const qualifier = conclusion;

  const filteredQuick = searchQuery.trim()
    ? QUICK_UNIVERSE.filter(
        (c) =>
          c.ticker.toLowerCase().includes(searchQuery.trim().toLowerCase()) ||
          c.name.toLowerCase().includes(searchQuery.trim().toLowerCase()),
      )
    : QUICK_UNIVERSE;

  return (
    <header className="no-print border-b border-[var(--border-subtle)] bg-[var(--bg-panel)] px-6 py-3">
      <div className="mx-auto flex max-w-[1440px] flex-col gap-3 xl:flex-row xl:items-center xl:justify-between">
        {/* Left Zone: Entity Identity + Single-line Metadata Strip */}
        <div className="min-w-0 flex-1">
          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/"
              title="Back to Coverage Home"
              className="inline-flex shrink-0 items-center gap-1 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-1 text-[11px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            >
              <ArrowLeft className="h-3 w-3" />
            </Link>
            <h1 className="text-base font-bold tracking-tight text-[var(--text-primary)]">
              {snap?.company_name || bundle.ticker}
            </h1>
            <span className="shrink-0 rounded border border-slate-300 bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-bold text-slate-800">
              {snap?.exchange || "US"}: {snap?.ticker || bundle.ticker}
            </span>
            <span className="shrink-0 rounded border border-blue-200 bg-blue-50 px-2 py-0.5 text-[11px] font-semibold text-blue-800">
              {sanitizeLabel(snap?.archetype || snap?.sector || "equity")}
            </span>
          </div>
          <div className="mt-1 flex flex-wrap items-center gap-x-2 gap-y-0.5 text-xs text-slate-500 tabular-nums">
            {Boolean(latestFy) && <span>FY{String(latestFy)}</span>}
            {Boolean(latestFy) && <span>·</span>}
            <span>Valuation Date: {snap?.valuation_date || "N/A"}</span>
            <span>·</span>
            <span>{sanitizeLabel(snap?.accounting_standard || "us_gaap")}</span>
            <span>·</span>
            <span>
              Currency: {ccy} ({currencySymbol(ccy)}M)
            </span>
            <span>·</span>
            <span>
              Market Price:{" "}
              <strong className="font-semibold text-[var(--text-primary)]">
                {formatCurrency(snap?.market_price, ccy)}
              </strong>
            </span>
          </div>
        </div>

        {/* Center + Right Controls */}
        <div className="flex flex-wrap items-center gap-2.5 xl:shrink-0">
          {/* Quick Navigation Search */}
          <div className="relative w-56 sm:w-64">
            <form onSubmit={handleSearchSubmit}>
              <Search className="pointer-events-none absolute left-2.5 top-2.5 h-3.5 w-3.5 text-[var(--text-muted)]" />
              <input
                ref={searchRef}
                type="text"
                value={searchQuery}
                onFocus={() => setSearchFocused(true)}
                onBlur={() => setTimeout(() => setSearchFocused(false), 150)}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="Search ticker or company..."
                className="w-full rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] py-1.5 pl-8 pr-11 text-xs text-[var(--text-primary)] outline-none focus:border-blue-500 focus:bg-[var(--bg-panel)]"
              />
              <kbd className="pointer-events-none absolute right-2 top-1.5 rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] px-1.5 py-0.5 font-mono text-[10px] text-[var(--text-muted)]">
                ⌘K
              </kbd>
            </form>
            {searchFocused && filteredQuick.length > 0 && (
              <div className="absolute left-0 right-0 top-9 z-30 rounded-md border border-[var(--border-strong)] bg-[var(--bg-panel)] py-1 shadow-lg">
                {filteredQuick.map((item) => (
                  <button
                    key={item.ticker}
                    type="button"
                    onMouseDown={() => {
                      setSearchFocused(false);
                      setSearchQuery("");
                      router.push(`/company/${encodeURIComponent(item.ticker)}`);
                    }}
                    className="flex w-full items-center justify-between px-3 py-1.5 text-left text-xs hover:bg-[var(--bg-elevated)]"
                  >
                    <span className="font-mono font-bold text-blue-700">{item.ticker}</span>
                    <span className="truncate pl-2 text-[var(--text-secondary)]">{item.name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {/* Verdict Pill + Qualifier + Primary Action */}
          <div className="flex items-center gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1">
            <span className={`rounded px-2 py-0.5 text-[11px] font-bold tracking-wide uppercase ${stanceBadgeCls}`}>
              {stanceLabel}
            </span>
            <ConclusionBadge conclusion={qualifier} />
          </div>

          <button
            onClick={handleRerun}
            disabled={running}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-md bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white shadow-xs hover:bg-blue-800 disabled:opacity-50"
          >
            {running ? <RefreshCw className="h-3.5 w-3.5 animate-spin" /> : <Play className="h-3.5 w-3.5" />}
            {running ? "Running..." : "Re-run Research"}
          </button>

          <button
            onClick={toggleTheme}
            title="Toggle light/dark theme"
            className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-1.5 text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            {dark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {jobMsg && (
        <div className="mx-auto mt-2 max-w-[1440px] text-[11px] text-[var(--accent-cyan)]">
          Pipeline Status: {jobMsg}
        </div>
      )}

      {isProvisional && (
        <div className="mx-auto mt-2.5 flex max-w-[1440px] items-center gap-2 rounded-md border border-amber-300 bg-amber-50 px-3 py-1.5 text-xs text-amber-900">
          <AlertTriangle className="h-4 w-4 shrink-0 text-amber-700" />
          <span>
            <strong>Provisional Valuation Caveat:</strong>{" "}
            {valGate?.note || "Upstream valuation carries provisional lease-note or ERP disclosures."}
          </span>
        </div>
      )}
    </header>
  );
}
