"use client";

import React from "react";

export type ResearchTab =
  | "overview"
  | "profile"
  | "industry"
  | "financials"
  | "analysis"
  | "forecasts"
  | "valuation"
  | "forensics"
  | "filings"
  | "macro"
  | "quant"
  | "thesis"
  | "report";

export interface PillarDef {
  id: string;
  label: string;
  tabs: { id: ResearchTab; label: string }[];
}

export const WORKFLOW_PILLARS: PillarDef[] = [
  {
    id: "overview_profile",
    label: "1. Overview & Profile",
    tabs: [
      { id: "overview", label: "1.1 Research Overview" },
      { id: "profile", label: "1.2 Company Profile" },
    ],
  },
  {
    id: "industry_financials",
    label: "2. Industry & Financials",
    tabs: [
      { id: "industry", label: "2.1 Industry & Competitive Landscape" },
      { id: "financials", label: "2.2 Financial Analysis & Statements" },
    ],
  },
  {
    id: "forecast_valuation",
    label: "3. Forecasting & Valuation",
    tabs: [
      { id: "forecasts", label: "3.1 Forecasting" },
      { id: "valuation", label: "3.2 Valuation" },
    ],
  },
  {
    id: "risk_filings_macro",
    label: "4. Risk, Filings & Macro",
    tabs: [
      { id: "forensics", label: "4.1 Risk & Forensic Analysis" },
      { id: "filings", label: "4.2 Filings & NLP Intelligence" },
      { id: "macro", label: "4.3 Macro & Market Intelligence" },
    ],
  },
  {
    id: "thesis_report",
    label: "5. Thesis & Report",
    tabs: [
      { id: "thesis", label: "5.1 Investment Thesis" },
      { id: "report", label: "5.2 Equity Research Report" },
    ],
  },
];

export function SidebarNav({
  activeTab,
  onSelectTab,
  contradictingCount = 0,
}: {
  activeTab: ResearchTab;
  onSelectTab: (tab: ResearchTab) => void;
  currentTicker?: string;
  contradictingCount?: number;
}) {
  const normalizedTab: ResearchTab =
    activeTab === "analysis" ? "financials" : activeTab === "quant" ? "macro" : activeTab;

  const activePillar =
    WORKFLOW_PILLARS.find((p) => p.tabs.some((t) => t.id === normalizedTab)) || WORKFLOW_PILLARS[0];

  return (
    <nav className="no-print border-b border-[var(--border-subtle)] bg-[var(--bg-panel)]">
      {/* Tier 1: Primary 5 Workflow Pillars */}
      <div className="mx-auto flex max-w-[1440px] items-center gap-1 overflow-x-auto px-6">
        {WORKFLOW_PILLARS.map((pillar) => {
          const isActive = pillar.id === activePillar.id;
          const showRiskBadge = pillar.id === "risk_filings_macro" && contradictingCount > 0;
          return (
            <button
              key={pillar.id}
              onClick={() => onSelectTab(pillar.tabs[0].id)}
              className={`relative flex shrink-0 items-center gap-2 border-b-2 px-4 py-3 text-xs font-semibold transition-colors ${
                isActive
                  ? "border-blue-700 text-blue-800"
                  : "border-transparent text-[var(--text-secondary)] hover:border-slate-300 hover:text-[var(--text-primary)]"
              }`}
            >
              <span>{pillar.label}</span>
              {showRiskBadge && (
                <span
                  title={`${contradictingCount} contradicting evidence items`}
                  className="inline-flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-100 px-1.5 text-[10px] font-bold text-rose-700 tabular-nums"
                >
                  {contradictingCount}
                </span>
              )}
            </button>
          );
        })}
      </div>

      {/* Tier 2: Secondary Sub-Navigation Bar (11 Workflow Modules) */}
      <div className="border-t border-[var(--border-subtle)] bg-[var(--bg-elevated)]/70">
        <div className="mx-auto flex max-w-[1440px] items-center gap-2 overflow-x-auto px-6 py-2">
          {activePillar.tabs.map((tab) => {
            const active = tab.id === normalizedTab;
            return (
              <button
                key={tab.id}
                onClick={() => onSelectTab(tab.id)}
                className={`shrink-0 rounded-md px-3 py-1.5 text-xs font-medium transition-colors ${
                  active
                    ? "border border-blue-200 bg-[var(--bg-panel)] font-semibold text-blue-800 shadow-xs"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-panel)]/70 hover:text-[var(--text-primary)]"
                }`}
              >
                {tab.label}
              </button>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
