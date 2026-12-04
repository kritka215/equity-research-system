"use client";

import React from "react";
import { Download, Printer } from "lucide-react";
import type { CompanyBundle } from "@/lib/types";
import type { ResearchTab } from "@/components/SidebarNav";
import { ConclusionBadge, EpistemicBadge, StatusBadge } from "@/components/Badges";
import { DataTable } from "@/components/DataTable";
import { getPdfUrl } from "@/lib/api";
import { formatCurrency, formatMetricByKey, formatPct, humanizeMetricKey } from "@/lib/format";

export function ThesisView({
  bundle,
  onNavigate,
}: {
  bundle: CompanyBundle;
  onNavigate?: (tab: ResearchTab) => void;
}) {
  const thesis = bundle.phase10.investment_thesis;
  const props = bundle.phase10.thesis_propositions || [];
  const evd = bundle.phase10.evidence_registry || [];
  const mon = bundle.phase10.evidence_monitor;
  const hist = bundle.phase10.thesis_history || [];
  const valGate = bundle.phase10.research_report?.metadata?.data_quality_gate?.valuation_outputs as
    | { status?: string; note?: string }
    | undefined;
  const isProvisional = valGate?.status === "available_with_caveats" || bundle.slug === "ADS" || bundle.slug === "HINDUNILVR";

  return (
    <div className="space-y-5">
      {isProvisional && (
        <div className="rounded-md border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-900">
          <strong>Provisional Valuation Caveat:</strong> {valGate?.note || "Valuation carries provisional lease-note disclosures."} Thesis conclusions involving valuation upside should be treated as conditional.
        </div>
      )}
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="max-w-3xl">
            <div className="flex items-center gap-2">
              <h3 className="text-sm font-bold text-[var(--text-primary)]">Investment Thesis Conclusion</h3>
              <EpistemicBadge label="ANALYST JUDGMENT" />
            </div>
            <p className="mt-1.5 text-xs leading-relaxed text-[var(--text-primary)]">{thesis?.conclusion_rationale}</p>
            <p className="mt-1 text-[11px] text-[var(--text-muted)]">{thesis?.confidence_methodology}</p>
          </div>
          <div className="flex flex-col items-end gap-2">
            <ConclusionBadge conclusion={thesis?.conclusion} />
            {onNavigate && (
              <div className="flex gap-2">
                <button
                  onClick={() => onNavigate("valuation")}
                  className="text-[11px] text-blue-300 hover:underline"
                >
                  Open Valuation Bridge →
                </button>
                <button
                  onClick={() => onNavigate("filings")}
                  className="text-[11px] text-blue-300 hover:underline"
                >
                  Inspect Filings & NLP →
                </button>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* 6 Structured Thesis Propositions */}
      <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
        {props.map((p) => (
          <div key={p.proposition_id} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="font-mono text-xs font-bold text-[var(--accent-cyan)]">
                {p.proposition_id} · {p.category}
              </span>
              <span className="rounded bg-[var(--bg-elevated)] px-2 py-0.5 text-[11px] text-[var(--text-secondary)]">
                {p.confidence_level}
              </span>
            </div>
            <p className="mt-1.5 text-xs font-medium text-[var(--text-primary)]">{p.claim}</p>

            {p.supporting_evidence.length > 0 && (
              <div className="mt-2.5 text-[11px] text-emerald-800">
                <strong>Supporting:</strong>
                <ul className="ml-4 list-disc space-y-0.5">
                  {p.supporting_evidence.map((s, i) => (
                    <li key={i}>{s}</li>
                  ))}
                </ul>
              </div>
            )}

            {p.contradicting_evidence.length > 0 && (
              <div className="mt-2 text-[11px] text-rose-800">
                <strong>Contradicting:</strong>
                <ul className="ml-4 list-disc space-y-0.5">
                  {p.contradicting_evidence.map((c, i) => (
                    <li key={i}>{c}</li>
                  ))}
                </ul>
              </div>
            )}

            {p.neutral_evidence.length > 0 && (
              <div className="mt-2 text-[11px] text-[var(--text-muted)]">
                <strong>Neutral:</strong> {p.neutral_evidence.join("; ")}
              </div>
            )}
          </div>
        ))}
      </div>

      {/* Evidence Monitor & History */}
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Evidence-for-or-Against Registry ({evd.length} items · Thesis v{mon?.thesis_version ?? 1})
          </h3>
          <span className="text-[11px] text-[var(--text-muted)]">
            Delta: {mon?.thesis_delta || "baseline"} · Continuous web polling: {String(mon?.continuous_internet_monitoring ?? false)}
          </span>
        </div>
        <DataTable
          rows={evd as unknown as Record<string, unknown>[]}
          searchable
          columns={[
            { key: "evidence_id", label: "ID" },
            { key: "source_type", label: "Class", render: (r) => <EpistemicBadge label={String(r.source_type)} /> },
            { key: "related_thesis_proposition", label: "Pillar" },
            { key: "evidence_direction", label: "Direction", render: (r) => <StatusBadge status={String(r.evidence_direction)} /> },
            { key: "normalised_claim", label: "Claim" },
            { key: "validation_status", label: "Validation" },
            { key: "publication_date", label: "Date" },
          ]}
        />
      </div>

      {hist.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Thesis Version History ({hist.length} runs)
          </h3>
          <DataTable
            rows={hist}
            columns={[
              { key: "version", label: "Version" },
              { key: "timestamp_utc", label: "Timestamp" },
              { key: "conclusion", label: "Conclusion" },
              { key: "delta_from_prior", label: "Delta" },
            ]}
          />
        </div>
      )}
    </div>
  );
}

function isEpistemicTag(val: string): boolean {
  const v = val.toUpperCase();
  return v === "FACT" || v === "MODEL ESTIMATE" || v === "ANALYST JUDGMENT";
}

function renderReportScalar(key: string, val: unknown, ccy: string): React.ReactNode {
  if (val === null || val === undefined || val === "") {
    return <span className="text-[var(--text-muted)]">N/A</span>;
  }
  if (typeof val === "boolean") {
    return (
      <span className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${val ? "bg-emerald-500/20 text-emerald-300" : "bg-slate-700/60 text-slate-300"}`}>
        {val ? "YES" : "NO"}
      </span>
    );
  }
  if (typeof val === "number") {
    const kl = key.toLowerCase();
    if (kl.includes("upside") || kl.includes("pct") || kl.includes("margin") || kl.includes("wacc") || kl.includes("growth") || kl.includes("roe")) {
      return <span className="font-mono tabular-nums">{formatPct(val, 2, kl.includes("upside"))}</span>;
    }
      if (kl.includes("price") || kl.includes("value_per_share") || kl.includes("implied_value")) {
      return <span className="font-mono tabular-nums">{formatCurrency(val, ccy)}</span>;
    }
    if (kl.includes("count") || kl.includes("version") || kl === "fiscal_year") {
      return <span className="font-mono tabular-nums">{Math.round(val)}</span>;
    }
    return <span className="font-mono tabular-nums">{formatMetricByKey(key, val, ccy)}</span>;
  }
  const str = String(val);
  if (isEpistemicTag(str)) {
    return <EpistemicBadge label={str} />;
  }
  return <span className="leading-relaxed text-[var(--text-primary)]">{str}</span>;
}

function ReportNode({
  nodeKey,
  value,
  ccy,
  depth = 0,
}: {
  nodeKey: string;
  value: unknown;
  ccy: string;
  depth?: number;
}) {
  if (value === null || value === undefined) return null;

  if (Array.isArray(value)) {
    if (value.length === 0) {
      return <div className="text-xs text-[var(--text-muted)]">None recorded.</div>;
    }
    if (typeof value[0] === "object" && value[0] !== null && !Array.isArray(value[0])) {
      const rows = value as Record<string, unknown>[];
      const cols = Object.keys(rows[0]).slice(0, 7);
      return (
        <DataTable
          rows={rows}
          columns={cols.map((k) => ({
            key: k,
            label: humanizeMetricKey(k),
            align: typeof rows[0][k] === "number" ? ("right" as const) : ("left" as const),
            render: (r: Record<string, unknown>) => renderReportScalar(k, r[k], ccy),
          }))}
        />
      );
    }
    return (
      <ul className="ml-4 list-disc space-y-1 text-xs text-[var(--text-primary)]">
        {value.map((item, idx) => (
          <li key={idx} className="leading-relaxed">
            {String(item)}
          </li>
        ))}
      </ul>
    );
  }

  if (typeof value === "object") {
    const entries = Object.entries(value as Record<string, unknown>);
    const scalarEntries = entries.filter(([, v]) => v === null || typeof v !== "object");
    const complexEntries = entries.filter(([, v]) => v !== null && typeof v === "object");

    return (
      <div className="space-y-3">
        {scalarEntries.length > 0 && (
          <div className={`grid grid-cols-1 gap-2 ${depth === 0 ? "md:grid-cols-2 lg:grid-cols-3" : "md:grid-cols-2"}`}>
            {scalarEntries.map(([k, v]) => (
              <div
                key={k}
                className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2 text-xs"
              >
                <div className="text-[10px] font-semibold uppercase tracking-wider text-[var(--text-muted)]">
                  {humanizeMetricKey(k)}
                </div>
                <div className="mt-1">{renderReportScalar(k, v, ccy)}</div>
              </div>
            ))}
          </div>
        )}

        {complexEntries.map(([k, v]) => (
          <div key={k} className="space-y-1.5">
            <h4 className="text-[11px] font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              {humanizeMetricKey(k)}
            </h4>
            <ReportNode nodeKey={k} value={v} ccy={ccy} depth={depth + 1} />
          </div>
        ))}
      </div>
    );
  }

  return <div className="text-xs">{renderReportScalar(nodeKey, value, ccy)}</div>;
}

export function ResearchReportView({
  bundle,
  onNavigate,
}: {
  bundle: CompanyBundle;
  onNavigate?: (tab: ResearchTab) => void;
}) {
  const report = bundle.phase10.research_report;
  const ccy = bundle.phase10.company_snapshot?.reporting_currency || "USD";
  const thesis = bundle.phase10.investment_thesis;

  if (!report) {
    return (
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-5 text-xs text-[var(--text-muted)]">
        Integrated research report not yet generated for this ticker. Click &quot;Re-run Research&quot; in the header.
      </div>
    );
  }

  const meta = report.metadata;
  const sec = report.sections as Record<string, unknown>;

  return (
    <div className="space-y-5">
      <div className="no-print flex flex-wrap items-center justify-between gap-3 rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div>
          <div className="flex items-center gap-2">
            <h2 className="text-sm font-bold text-[var(--text-primary)]">
              Institutional Equity Research Report · {meta.company_name} ({meta.ticker})
            </h2>
            <ConclusionBadge conclusion={thesis?.conclusion} />
          </div>
          <div className="mt-1 text-[11px] text-[var(--text-muted)]">
            Report v{meta.report_version} · Valuation Date: {meta.valuation_date} · Reporting Currency: {ccy} · Generated:{" "}
            {meta.generated_at_utc}
          </div>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          {onNavigate && (
            <button
              onClick={() => onNavigate("valuation")}
              className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs text-blue-300 hover:border-blue-500/40"
            >
              Open Valuation Model →
            </button>
          )}
          <button
            onClick={() => window.print()}
            className="inline-flex items-center gap-1.5 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-1.5 text-xs font-medium hover:text-[var(--text-primary)]"
          >
            <Printer className="h-3.5 w-3.5" /> Print
          </button>
          <a
            href={getPdfUrl(bundle.ticker)}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 rounded bg-blue-700 px-3 py-1.5 text-xs font-semibold text-white hover:bg-blue-800"
          >
            <Download className="h-3.5 w-3.5" /> Download Multi-Page PDF Report
          </a>
        </div>
      </div>

      {/* Institutional Cover Banner */}
      <div className="rounded-md border border-slate-300 bg-slate-900 p-6 text-white">
        <div className="text-[11px] font-bold uppercase tracking-widest text-teal-300">
          Institutional Equity Research Report · {meta.company_name} ({meta.ticker})
        </div>
        <div className="mt-2 grid grid-cols-2 gap-4 text-xs md:grid-cols-4">
          <div>
            <div className="text-slate-400">Valuation Date</div>
            <div className="mt-0.5 font-semibold">{meta.valuation_date}</div>
          </div>
          <div>
            <div className="text-slate-400">Reporting Currency</div>
            <div className="mt-0.5 font-semibold">{ccy}</div>
          </div>
          <div>
            <div className="text-slate-400">Base Intrinsic Value</div>
            <div className="mt-0.5 font-semibold">{formatCurrency(bundle.phase10.valuation_bridge?.base_implied_value, ccy)}</div>
          </div>
          <div>
            <div className="text-slate-400">Research Conclusion</div>
            <div className="mt-0.5 font-semibold">{thesis?.conclusion || "See Section 2"}</div>
          </div>
        </div>
      </div>

      {/* Formatted multi-section report reader */}
      <div className="space-y-4">
        {Object.entries(sec).map(([sectionKey, content], idx) => (
          <section
            key={sectionKey}
            className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-5"
          >
            <div className="mb-3 flex items-center justify-between border-b border-[var(--border-subtle)] pb-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--accent-cyan)]">
                {idx + 1}. {humanizeMetricKey(sectionKey)}
              </h3>
            </div>
            <ReportNode nodeKey={sectionKey} value={content} ccy={ccy} />
          </section>
        ))}
      </div>
    </div>
  );
}
