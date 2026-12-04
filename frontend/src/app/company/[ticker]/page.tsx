"use client";

import React, { useCallback, useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import type { CompanyBundle } from "@/lib/types";
import { fetchCompanyBundle } from "@/lib/api";
import { CompanyHeader } from "@/components/CompanyHeader";
import { SidebarNav, type ResearchTab } from "@/components/SidebarNav";
import { FinancialsView, ForecastsView, OverviewView } from "@/components/views/OverviewAndFinancialsViews";
import { CompanyProfileView } from "@/components/views/CompanyProfileView";
import { IndustryView, MacroView, ValuationView } from "@/components/views/ValuationIndustryMacroViews";
import { FilingsNlpView, ForensicsView, QuantResearchView } from "@/components/views/ForensicsFilingsQuantViews";
import { ResearchReportView, ThesisView } from "@/components/views/ThesisAndReportViews";

export default function CompanyWorkspacePage() {
  const params = useParams<{ ticker: string }>();
  const rawTicker = decodeURIComponent(params.ticker || "NKE");
  const [bundle, setBundle] = useState<CompanyBundle | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [activeTab, setActiveTab] = useState<ResearchTab>("overview");

  const loadData = useCallback(async () => {
    try {
      setLoading(true);
      setError(null);
      const data = await fetchCompanyBundle(rawTicker);
      setBundle(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load company research bundle");
    } finally {
      setLoading(false);
    }
  }, [rawTicker]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center text-sm text-[var(--text-secondary)]">
        Loading integrated research workspace for <strong className="ml-1 font-mono">{rawTicker}</strong>...
      </div>
    );
  }

  if (error || !bundle) {
    return (
      <div className="mx-auto max-w-2xl px-6 py-16">
        <div className="rounded border border-rose-500/40 bg-rose-500/10 p-6">
          <h1 className="text-base font-bold text-rose-300">Unable to Load Ticker: {rawTicker}</h1>
          <p className="mt-2 text-xs text-rose-200">{error || "Company bundle unavailable."}</p>
          <Link href="/" className="mt-4 inline-block text-xs font-semibold text-blue-400 hover:underline">
            ← Return to Terminal Home
          </Link>
        </div>
      </div>
    );
  }

  const propsConCount = (bundle.phase10.thesis_propositions || []).reduce(
    (acc, p) => acc + (p.contradicting_evidence?.length ?? 0),
    0,
  );
  const contradictingCount = Math.max(bundle.phase10.evidence_monitor?.contradicting_count ?? 0, propsConCount);

  return (
    <div className="flex min-h-screen flex-col">
      <CompanyHeader bundle={bundle} onRefreshed={loadData} />
      <SidebarNav
        activeTab={activeTab}
        onSelectTab={setActiveTab}
        currentTicker={bundle.ticker}
        contradictingCount={contradictingCount}
      />
      <main className="mx-auto w-full max-w-[1440px] flex-1 overflow-x-hidden px-6 py-5">
        {activeTab === "overview" && <OverviewView bundle={bundle} onNavigate={setActiveTab} />}
        {activeTab === "profile" && <CompanyProfileView bundle={bundle} />}
        {activeTab === "financials" && <FinancialsView bundle={bundle} initialPanel="statements" />}
        {activeTab === "analysis" && <FinancialsView bundle={bundle} initialPanel="analysis" />}
        {activeTab === "forecasts" && <ForecastsView bundle={bundle} onNavigate={setActiveTab} />}
        {activeTab === "valuation" && <ValuationView bundle={bundle} onNavigate={setActiveTab} />}
        {activeTab === "industry" && <IndustryView bundle={bundle} />}
        {activeTab === "macro" && <MacroView bundle={bundle} />}
        {activeTab === "forensics" && <ForensicsView bundle={bundle} />}
        {activeTab === "filings" && <FilingsNlpView bundle={bundle} />}
        {activeTab === "quant" && <QuantResearchView bundle={bundle} />}
        {activeTab === "thesis" && <ThesisView bundle={bundle} onNavigate={setActiveTab} />}
        {activeTab === "report" && <ResearchReportView bundle={bundle} onNavigate={setActiveTab} />}
      </main>
    </div>
  );
}
