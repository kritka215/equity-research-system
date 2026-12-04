"use client";

import React from "react";
import { AlertTriangle, CheckCircle2, Info } from "lucide-react";
import type { AnalyticalInsight } from "@/lib/analytics";

export function AnalyticalInsights({
  insights,
  title = "Analytical Interpretation",
}: {
  insights: AnalyticalInsight[];
  title?: string;
}) {
  if (!insights.length) return null;

  return (
    <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
          {title}
        </h3>
        <span className="text-[11px] text-[var(--text-muted)]">Computed from loaded model & filing series</span>
      </div>
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {insights.map((ins, i) => {
          const style =
            ins.severity === "positive"
              ? "border-emerald-500/30 bg-emerald-500/5 text-emerald-300"
              : ins.severity === "caution"
              ? "border-amber-500/30 bg-amber-500/5 text-amber-300"
              : "border-blue-500/30 bg-blue-500/5 text-blue-300";
          const Icon =
            ins.severity === "positive"
              ? CheckCircle2
              : ins.severity === "caution"
              ? AlertTriangle
              : Info;
          return (
            <div key={i} className={`rounded border p-3 ${style}`}>
              <div className="flex items-center gap-1.5 text-xs font-semibold">
                <Icon className="h-3.5 w-3.5 shrink-0" />
                <span>{ins.title}</span>
              </div>
              <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-primary)]">{ins.summary}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
