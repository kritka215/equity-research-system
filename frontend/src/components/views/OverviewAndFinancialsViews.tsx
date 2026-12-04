"use client";

import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  ComposedChart,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, CheckCircle2, Download, Info, Search } from "lucide-react";
import type { CompanyBundle } from "@/lib/types";
import type { ResearchTab } from "@/components/SidebarNav";
import { FinancialAnalysisView } from "@/components/views/FinancialAnalysisView";
import {
  currencyMillionsHeader,
  formatCurrency,
  formatMetricByKey,
  formatMillions,
  formatPct,
  humanizeMetricKey,
  sanitizeEmbeddedTokens,
  sanitizeLabel,
} from "@/lib/format";
import { buildForecastInsights } from "@/lib/analytics";
import { generateStructuredInsights } from "@/lib/insightEngine";
import {
  BANKING_BALANCE_LINES,
  BANKING_INCOME_LINES,
  formatStatementCell,
  INDUSTRIAL_BALANCE_LINES,
  INDUSTRIAL_CASHFLOW_LINES,
  INDUSTRIAL_INCOME_LINES,
  runStatementReconciliations,
  sortStatementsChronological,
  type Row,
  type StatementDisplayMode,
  type StatementKind,
} from "@/lib/statements";
import { ConclusionBadge, EpistemicBadge, StatusBadge } from "@/components/Badges";
import { DataTable, type ColumnDef } from "@/components/DataTable";
import { AnalyticalInsights } from "@/components/AnalyticalInsights";

export function OverviewView({
  bundle,
  onNavigate,
}: {
  bundle: CompanyBundle;
  onNavigate?: (tab: ResearchTab) => void;
}) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const isBank = snap?.archetype === "banking";
  const bridge = bundle.phase10.valuation_bridge;
  const thesis = bundle.phase10.investment_thesis;
  const gate = bundle.phase10.research_report?.metadata?.data_quality_gate || {};
  const valGate = gate?.valuation_outputs as { status?: string; note?: string } | undefined;
  const dcfRows = bundle.valuation_details.dcf_summary || [];
  const hasProvisionalIfrs16 = dcfRows.some((r) => String(r.status || "").includes("PROVISIONAL"));
  const isProvisional = valGate?.status === "available_with_caveats" || hasProvisionalIfrs16;

  const hist = useMemo(
    () =>
      sortStatementsChronological(
        isBank ? bundle.financials.jpm_banking_history || [] : bundle.financials.canonical_annual_history || [],
      ),
    [isBank, bundle.financials],
  );
  const latest = hist.length > 0 ? hist[hist.length - 1] : null;
  const prev = hist.length > 1 ? hist[hist.length - 2] : null;
  const ratios = useMemo(
    () => (isBank ? bundle.financials.banking_performance || [] : bundle.financials.performance_ratios || []),
    [isBank, bundle.financials],
  );
  const wc = useMemo(() => bundle.financials.performance_working_capital || [], [bundle.financials]);
  const dupont = useMemo(() => bundle.financials.performance_dupont || [], [bundle.financials]);
  const evd = bundle.phase10.evidence_registry || [];
  const props = bundle.phase10.thesis_propositions || [];

  const structuredInsights = useMemo(
    () =>
      generateStructuredInsights({
        isBank,
        hist,
        ratios,
        workingCapital: wc,
        dupont,
        currency: ccy,
      }),
    [isBank, hist, ratios, wc, dupont, ccy],
  );

  const chartData = hist.slice(-7).map((r) => {
    const rev = Number(r.revenue ?? r.total_revenue ?? r.net_interest_income ?? 0);
    const ebit = Number(isBank ? r.net_income_common ?? 0 : r.operating_income ?? r.ebit ?? 0);
    const ni = Number(r.net_income_continuing ?? r.net_income ?? r.net_income_common ?? 0);
    const marginPct = rev > 0 ? Number(((ebit / rev) * 100).toFixed(1)) : 0;
    return {
      fy: `FY${r.fiscal_year}`,
      topLine: rev,
      midLine: ebit,
      bottomLine: ni,
      marginPct,
    };
  });

  const strengths = props.filter((p) => p.supporting_evidence.length > p.contradicting_evidence.length).slice(0, 4);
  const riskItems = props.flatMap((p) =>
    p.contradicting_evidence.map((c) => ({ id: `${p.proposition_id}-${c.slice(0, 16)}`, category: p.category, text: c })),
  );
  const nextQuestions = structuredInsights.flatMap((i) => i.nextSteps).slice(0, 4);

  // Compute contextual YoY and margin subtext strictly from historical rows
  const topCurr = Number(latest?.net_interest_income ?? latest?.revenue ?? NaN);
  const topPrev = Number(prev?.net_interest_income ?? prev?.revenue ?? NaN);
  const topYoY = Number.isFinite(topCurr) && Number.isFinite(topPrev) && topPrev > 0 ? (topCurr - topPrev) / topPrev : null;

  const midCurr = Number(isBank ? latest?.net_income_common : latest?.operating_income ?? NaN);
  const midPrev = Number(isBank ? prev?.net_income_common : prev?.operating_income ?? NaN);
  const midYoY = Number.isFinite(midCurr) && Number.isFinite(midPrev) && midPrev !== 0 ? (midCurr - midPrev) / Math.abs(midPrev) : null;
  const midMargin = !isBank && Number.isFinite(midCurr) && Number.isFinite(topCurr) && topCurr > 0 ? midCurr / topCurr : null;

  const botCurr = Number(isBank ? latest?.common_equity : latest?.net_income_continuing ?? latest?.net_income ?? NaN);
  const botMargin = !isBank && Number.isFinite(botCurr) && Number.isFinite(topCurr) && topCurr > 0 ? botCurr / topCurr : null;

  const propSup = props.reduce((acc, p) => acc + p.supporting_evidence.length, 0);
  const propCon = props.reduce((acc, p) => acc + p.contradicting_evidence.length, 0);
  const supCount = Math.max(bundle.phase10.evidence_monitor?.supporting_count ?? 0, propSup);
  const conCount = Math.max(bundle.phase10.evidence_monitor?.contradicting_count ?? 0, propCon);
  const totalEv = supCount + conCount;
  const supPct = totalEv > 0 ? (supCount / totalEv) * 100 : 0;
  const conPct = totalEv > 0 ? (conCount / totalEv) * 100 : 0;

  const inferTargetTab = (step: string): ResearchTab => {
    const s = step.toLowerCase();
    if (s.includes("beneish") || s.includes("sloan") || s.includes("forensic") || s.includes("piotroski")) return "forensics";
    if (s.includes("filing") || s.includes("nlp") || s.includes("10-k") || s.includes("10-q") || s.includes("guidance")) return "filings";
    if (s.includes("forecast") || s.includes("model")) return "forecasts";
    if (s.includes("valuation") || s.includes("residual income") || s.includes("ifrs 16") || s.includes("wacc")) return "valuation";
    if (s.includes("dupont") || s.includes("profitability") || s.includes("dio") || s.includes("margin")) return "analysis";
    return "thesis";
  };

  return (
    <div className="space-y-5">
      {/* Provisional Valuation / Data Quality Alert */}
      {isProvisional && (
        <div className="flex items-start gap-2.5 rounded-md border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-900">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-700" />
          <div>
            <div className="font-bold uppercase tracking-wide text-amber-900">
              Provisional Valuation Status — Methodological Caveat
            </div>
            <p className="mt-0.5 leading-relaxed">
              {valGate?.note || "Valuation carries provisional unadjusted IFRS 16 lease or ERP assumptions."}{" "}
              {hasProvisionalIfrs16 &&
                "Upstream DCF summary rows are tagged PROVISIONAL_UNADJUSTED_IFRS16; inspect the Valuation module for Method A lease-adjusted diagnostics."}
            </p>
          </div>
        </div>
      )}

      {/* Executive KPI Strip */}
      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
        <KpiCard
          label={isBank ? `NII (FY${latest?.fiscal_year ?? "—"})` : `Revenue (FY${latest?.fiscal_year ?? "—"})`}
          value={formatMillions(latest?.net_interest_income ?? latest?.revenue, ccy)}
          subtext={topYoY !== null ? `${formatPct(topYoY, 1, true)} YoY` : undefined}
          tag="FACT"
        />
        <KpiCard
          label={isBank ? "Net Income (Common)" : "EBIT / Operating Inc."}
          value={formatMillions(isBank ? latest?.net_income_common : latest?.operating_income, ccy)}
          subtext={
            [
              midMargin !== null ? `${formatPct(midMargin, 1)} Margin` : null,
              midYoY !== null ? `${formatPct(midYoY, 1, true)} YoY` : null,
            ]
              .filter(Boolean)
              .join(" · ") || undefined
          }
          tag="FACT"
        />
        <KpiCard
          label={isBank ? "Common Equity" : "Net Income (Cont.)"}
          value={formatMillions(isBank ? latest?.common_equity : latest?.net_income_continuing ?? latest?.net_income, ccy)}
          subtext={botMargin !== null ? `${formatPct(botMargin, 1)} Margin` : undefined}
          tag="FACT"
        />
        <KpiCard
          label={isProvisional ? "Base Value (Provisional)" : "Base Intrinsic Value"}
          value={formatCurrency(bridge?.base_implied_value, ccy)}
          subtext={
            bridge?.market_price != null ? `vs. ${formatCurrency(bridge.market_price, ccy)} Current Price` : undefined
          }
          tag="MODEL ESTIMATE"
        />
        <KpiCard
          label="Implied Upside"
          value={formatPct(bridge?.base_vs_market_upside_pct, 1, true)}
          subtext={
            bridge?.bear_implied_value != null && bridge?.bull_implied_value != null
              ? `Range: ${formatCurrency(bridge.bear_implied_value, ccy)}–${formatCurrency(bridge.bull_implied_value, ccy)}`
              : undefined
          }
          tag="MODEL ESTIMATE"
          highlight={bridge?.base_vs_market_upside_pct}
        />
        <div className="flex flex-col justify-between rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3.5">
          <div>
            <div className="flex items-center justify-between gap-1">
              <span className="text-[11px] font-medium text-[var(--text-muted)]">Evidence Balance</span>
              <EpistemicBadge label="ANALYST JUDGMENT" />
            </div>
            <div className="mt-1.5 text-sm font-bold text-[var(--text-primary)] tabular-nums">
              {supCount} Supporting / {conCount} Contradicting
            </div>
          </div>
          <div className="mt-2">
            <div className="flex h-1.5 w-full overflow-hidden rounded-full bg-slate-200">
              {supPct > 0 && <div style={{ width: `${supPct}%` }} className="bg-emerald-600" />}
              {conPct > 0 && <div style={{ width: `${conPct}%` }} className="bg-rose-600" />}
            </div>
          </div>
        </div>
      </div>

      {/* Business Context + Executive Thesis */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4 lg:col-span-2">
          <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="text-sm font-bold text-[var(--text-primary)]">
                Historical Financial Scale & Profitability {currencyMillionsHeader(ccy)}
              </h2>
              <p className="text-[11px] text-[var(--text-muted)]">
                {snap?.company_name} · {sanitizeLabel(snap?.sector || snap?.archetype)} · {snap?.exchange} (
                {sanitizeLabel(snap?.accounting_standard || "us_gaap")}) · {hist.length} annual periods available
              </p>
            </div>
            <EpistemicBadge label="FACT" />
          </div>
          <div className="h-64 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <ComposedChart data={chartData} margin={{ top: 8, right: 12, left: 4, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="fy" stroke="#475569" fontSize={11} />
                <YAxis yAxisId="left" stroke="#475569" fontSize={11} />
                {!isBank && (
                  <YAxis yAxisId="right" orientation="right" stroke="#b45309" fontSize={11} unit="%" />
                )}
                <Tooltip
                  formatter={(v: unknown, name: unknown) =>
                    String(name).includes("%") ? `${Number(v).toFixed(1)}%` : formatMillions(v, ccy)
                  }
                  contentStyle={{ backgroundColor: "#ffffff", borderColor: "#cbd5e1", fontSize: 12, color: "#0f172a" }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar
                  yAxisId="left"
                  dataKey="topLine"
                  name={isBank ? `NII ${currencyMillionsHeader(ccy)}` : `Revenue ${currencyMillionsHeader(ccy)}`}
                  fill="#1d4ed8"
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={false}
                />
                <Bar
                  yAxisId="left"
                  dataKey="bottomLine"
                  name={`Net Income ${currencyMillionsHeader(ccy)}`}
                  fill="#0f766e"
                  radius={[3, 3, 0, 0]}
                  isAnimationActive={false}
                />
                {!isBank && (
                  <Line
                    yAxisId="right"
                    type="monotone"
                    dataKey="marginPct"
                    name="EBIT Margin %"
                    stroke="#b45309"
                    strokeWidth={2.5}
                    dot={{ r: 3 }}
                    isAnimationActive={false}
                  />
                )}
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="flex flex-col justify-between rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div>
            <div className="mb-2 flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                Executive Analytical Summary
              </h3>
              <ConclusionBadge conclusion={thesis?.conclusion} />
            </div>
            <p className="text-xs leading-relaxed text-[var(--text-primary)]">
              {thesis?.conclusion_rationale || "No thesis rationale available."}
            </p>
          </div>
          <div className="mt-4 space-y-2 border-t border-[var(--border-subtle)] pt-3 text-xs">
            <div className="flex justify-between">
              <span className="text-[var(--text-muted)]">Peers Configured</span>
              <span className="font-mono text-[var(--text-primary)]">{snap?.peers?.join(", ") || "None"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[var(--text-muted)]">Valuation Approach</span>
              <span className="font-mono text-[var(--text-primary)]">{isBank ? "Residual Income" : "DCF (FCFF) & Comps"}</span>
            </div>
            <div className="flex justify-between">
              <span className="text-[var(--text-muted)]">Tracked Evidence Items</span>
              <span className="font-mono text-[var(--text-primary)]">{evd.length}</span>
            </div>
          </div>
        </div>
      </div>

      {/* Automatically Identified Developments */}
      {structuredInsights.length > 0 && (
        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Automatically Identified Financial Developments
            </h3>
            {onNavigate && (
              <button
                onClick={() => onNavigate("analysis")}
                className="text-xs font-semibold text-blue-700 hover:underline"
              >
                View Full Analysis & Decomposition ({structuredInsights.length}) →
              </button>
            )}
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
            {structuredInsights.slice(0, 4).map((ins) => (
              <div
                key={ins.id}
                className={`rounded border p-3 ${
                  ins.severity === "caution"
                    ? "border-amber-300 bg-amber-50/70"
                    : ins.severity === "positive"
                    ? "border-emerald-300 bg-emerald-50/70"
                    : "border-[var(--border-subtle)] bg-[var(--bg-elevated)]"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span
                      className={`h-2 w-2 rounded-full ${
                        ins.severity === "caution"
                          ? "bg-amber-500"
                          : ins.severity === "positive"
                          ? "bg-emerald-600"
                          : "bg-slate-400"
                      }`}
                    />
                    <span className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">
                      {ins.category} · {ins.materiality} Materiality
                    </span>
                    <span
                      title={`Provenance: ${ins.sourceRef}`}
                      className="inline-flex cursor-help items-center text-[var(--text-muted)] hover:text-[var(--text-primary)]"
                    >
                      <Info className="h-3 w-3" />
                    </span>
                  </div>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-semibold uppercase ${
                      ins.severity === "caution"
                        ? "bg-amber-100 text-amber-800"
                        : ins.severity === "positive"
                        ? "bg-emerald-100 text-emerald-800"
                        : "bg-slate-200 text-slate-700"
                    }`}
                  >
                    {ins.severity === "caution" ? "Watch" : ins.severity === "positive" ? "Positive" : "Neutral"}
                  </span>
                </div>
                <div className="mt-1 text-xs font-bold text-[var(--text-primary)]">{ins.headline}</div>
                <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">{ins.observation}</p>
                <div className="mt-1.5 font-mono text-[11px] text-[var(--text-primary)]">{ins.numericalEvidence}</div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Two-Column Asymmetric Layout: Supporting Pillars vs. Risks */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-md border border-emerald-200 bg-emerald-50/40 p-4">
          <h3 className="mb-2.5 text-xs font-bold uppercase tracking-wider text-emerald-900">
            Key Supporting Pillars & Strengths
          </h3>
          {strengths.length > 0 ? (
            <ul className="space-y-2 text-xs text-[var(--text-secondary)]">
              {strengths.map((p) => (
                <li key={p.proposition_id} className="leading-relaxed">
                  <strong className="text-[var(--text-primary)]">{sanitizeLabel(p.category)}:</strong>{" "}
                  {sanitizeEmbeddedTokens(p.claim)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-[var(--text-muted)]">No net-supporting pillars recorded.</p>
          )}
        </div>

        <div className="rounded-md border border-rose-200 bg-rose-50/40 p-4">
          <h3 className="mb-2.5 text-xs font-bold uppercase tracking-wider text-rose-900">
            Major Risks & Contradicting Evidence ({riskItems.length})
          </h3>
          {riskItems.length > 0 ? (
            <ul className="space-y-2 text-xs text-[var(--text-secondary)]">
              {riskItems.map((item) => (
                <li key={item.id} className="leading-relaxed">
                  <strong className="text-[var(--text-primary)]">{sanitizeLabel(item.category)}:</strong>{" "}
                  {sanitizeEmbeddedTokens(item.text)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-[var(--text-muted)]">No contradicting evidence flags recorded.</p>
          )}
        </div>
      </div>

      {/* Actionable "Investigate Next" Checklist */}
      <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div className="mb-2.5 flex items-center justify-between">
          <h3 className="text-xs font-bold uppercase tracking-wider text-blue-800">
            What an Analyst Should Investigate Next
          </h3>
          <span className="text-[11px] text-[var(--text-muted)]">Click an item to jump directly to the module</span>
        </div>
        {nextQuestions.length > 0 ? (
          <div className="grid grid-cols-1 gap-2 md:grid-cols-2">
            {nextQuestions.map((q, idx) => {
              const target = inferTargetTab(q);
              return (
                <button
                  key={idx}
                  type="button"
                  onClick={() => onNavigate?.(target)}
                  className="flex items-center justify-between gap-2 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-3 py-2 text-left text-xs text-[var(--text-primary)] transition-colors hover:border-blue-300 hover:bg-blue-50"
                >
                  <span className="leading-relaxed">{q}</span>
                  <span className="shrink-0 font-semibold text-blue-700">→</span>
                </button>
              );
            })}
          </div>
        ) : (
          <p className="text-xs text-[var(--text-muted)]">Review Valuation assumptions and recent filings.</p>
        )}
      </div>
    </div>
  );
}

function KpiCard({
  label,
  value,
  subtext,
  tag,
  highlight,
}: {
  label: string;
  value: string;
  subtext?: string;
  tag: string;
  highlight?: number | null;
}) {
  let color = "text-[var(--text-primary)]";
  if (highlight !== undefined && highlight !== null) {
    color = highlight > 0 ? "text-emerald-700" : highlight < 0 ? "text-rose-700" : "text-[var(--text-primary)]";
  }
  return (
    <div className="flex flex-col justify-between rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3.5">
      <div className="flex items-center justify-between gap-1">
        <span className="text-[11px] font-medium text-[var(--text-muted)]">{label}</span>
        <EpistemicBadge label={tag} />
      </div>
      <div className="mt-1.5">
        <div className={`text-base font-bold tabular-nums ${color}`}>{value}</div>
        {subtext && <div className="mt-0.5 text-[11px] text-[var(--text-muted)] tabular-nums">{subtext}</div>}
      </div>
    </div>
  );
}

export function FinancialsView({
  bundle,
  initialPanel = "statements",
}: {
  bundle: CompanyBundle;
  initialPanel?: "statements" | "analysis";
}) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const isBank = snap?.archetype === "banking";

  const [panel, setPanel] = useState<"statements" | "analysis">(initialPanel);
  const [stmt, setStmt] = useState<StatementKind>("income");
  const [mode, setMode] = useState<StatementDisplayMode>("reported");
  const [periodLimit, setPeriodLimit] = useState<"5y" | "all">("all");
  const [lineFilter, setLineFilter] = useState("");

  const rawHist = useMemo(
    () =>
      sortStatementsChronological(
        isBank ? bundle.financials.jpm_banking_history || [] : bundle.financials.canonical_annual_history || [],
      ),
    [isBank, bundle.financials],
  );

  const visibleRows = useMemo(
    () => (periodLimit === "5y" ? rawHist.slice(-5) : rawHist),
    [rawHist, periodLimit],
  );

  const lineDefs = useMemo(() => {
    if (isBank) {
      return stmt === "balance" ? BANKING_BALANCE_LINES : BANKING_INCOME_LINES;
    }
    if (stmt === "balance") return INDUSTRIAL_BALANCE_LINES;
    if (stmt === "cashflow") return INDUSTRIAL_CASHFLOW_LINES;
    return INDUSTRIAL_INCOME_LINES;
  }, [isBank, stmt]);

  const filteredLines = useMemo(() => {
    const q = lineFilter.trim().toLowerCase();
    return lineDefs.filter((def) => {
      if (q && !def.label.toLowerCase().includes(q) && !def.key.toLowerCase().includes(q)) {
        return false;
      }
      // Keep core subtotal/total lines plus any line with at least one reported value
      if (def.isSubtotal || def.isTotal) return true;
      return visibleRows.some((r) => formatStatementCell(r, null, def, "reported", ccy).text !== "—");
    });
  }, [lineDefs, lineFilter, visibleRows, ccy]);

  const reconciliations = useMemo(() => runStatementReconciliations(rawHist, isBank, ccy), [rawHist, isBank, ccy]);
  const latestFy = rawHist.length > 0 ? rawHist[rawHist.length - 1]?.fiscal_year : null;

  const handleExportCsv = () => {
    const header = ["Line Item", ...visibleRows.map((r) => `FY${String(r.fiscal_year)}`)];
    const body = filteredLines.map((def) => [
      `"${def.label.replace(/"/g, '""')}"`,
      ...visibleRows.map((r, idx) => {
        const globalIdx = rawHist.findIndex((x) => String(x.fiscal_year) === String(r.fiscal_year));
        const prev = globalIdx > 0 ? rawHist[globalIdx - 1] : idx > 0 ? visibleRows[idx - 1] : null;
        return `"${formatStatementCell(r, prev, def, mode, ccy).text}"`;
      }),
    ]);
    const csv = [header.join(","), ...body.map((row) => row.join(","))].join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${bundle.slug}_${stmt}_${mode}.csv`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-5">
      {/* Top Module Switcher: 3-Statements vs Analytical Ratios & Insights */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setPanel("statements")}
            className={`rounded-md px-3.5 py-1.5 text-xs font-semibold ${
              panel === "statements"
                ? "bg-blue-700 text-white"
                : "border border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            3-Statement Financials (Accounting Format)
          </button>
          <button
            onClick={() => setPanel("analysis")}
            className={`rounded-md px-3.5 py-1.5 text-xs font-semibold ${
              panel === "analysis"
                ? "bg-blue-700 text-white"
                : "border border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            Ratios, DuPont &amp; Automatic Insights
          </button>
        </div>
        {panel === "statements" && (
          <button
            onClick={handleExportCsv}
            className="inline-flex items-center gap-1.5 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-xs font-medium text-[var(--text-primary)] hover:border-blue-300 hover:bg-blue-50"
          >
            <Download className="h-3.5 w-3.5" /> Export CSV
          </button>
        )}
      </div>

      {panel === "analysis" ? (
        <FinancialAnalysisView bundle={bundle} />
      ) : (
        <>
          {/* Controls Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3.5">
        <div className="flex flex-wrap items-center gap-1.5">
          {(isBank
            ? [
                { id: "income" as StatementKind, label: "Banking Income & Credit" },
                { id: "balance" as StatementKind, label: "Balance Sheet & Capital" },
              ]
            : [
                { id: "income" as StatementKind, label: "Income Statement" },
                { id: "balance" as StatementKind, label: "Balance Sheet" },
                { id: "cashflow" as StatementKind, label: "Cash Flow Statement" },
              ]
          ).map((t) => (
            <button
              key={t.id}
              onClick={() => setStmt(t.id)}
              className={`rounded px-3 py-1.5 text-xs font-semibold ${
                stmt === t.id
                  ? "border border-blue-300 bg-blue-50 text-blue-800"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {/* Display Mode: Reported / Common-Size / YoY */}
          <div className="flex rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-0.5 text-xs">
            {(
              [
                { id: "reported", label: `Reported ${currencyMillionsHeader(ccy)}` },
                { id: "common_size", label: stmt === "balance" ? "Common-Size (% Assets)" : "Common-Size (% Rev)" },
                { id: "yoy", label: "YoY Change" },
              ] as { id: StatementDisplayMode; label: string }[]
            ).map((m) => (
              <button
                key={m.id}
                onClick={() => setMode(m.id)}
                className={`rounded px-2.5 py-1 text-[11px] font-medium ${
                  mode === m.id ? "bg-white font-semibold text-blue-800 shadow-xs" : "text-[var(--text-secondary)]"
                }`}
              >
                {m.label}
              </button>
            ))}
          </div>

          <button
            onClick={() => setPeriodLimit(periodLimit === "5y" ? "all" : "5y")}
            className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2.5 py-1.5 text-[11px] font-medium text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
          >
            {periodLimit === "5y" ? `Showing Last 5Y (${rawHist.length}Y avail.)` : `Showing All ${rawHist.length}Y`}
          </button>

          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[var(--text-muted)]" />
            <input
              type="text"
              value={lineFilter}
              onChange={(e) => setLineFilter(e.target.value)}
              placeholder="Search line item..."
              className="w-40 rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] py-1.5 pl-8 pr-2 text-xs text-[var(--text-primary)] outline-none focus:border-blue-500"
            />
          </div>
        </div>
      </div>

      {/* Conventional Columnar Financial Statement Table */}
      <div className="overflow-x-auto rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)]">
        <div className="flex items-center justify-between border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-4 py-2 text-[11px] text-[var(--text-secondary)]">
          <span>
            <strong>{snap?.company_name}</strong> · Historical Annual{" "}
            {stmt === "income" ? "Income Statement" : stmt === "balance" ? "Balance Sheet" : "Cash Flow Statement"} ·{" "}
            {mode === "reported"
              ? `Currency: ${ccy} Millions (EPS in ${ccy}/sh)`
              : mode === "common_size"
              ? stmt === "balance"
                ? "Common-Size (% of Total Assets)"
                : "Common-Size (% of Revenue)"
              : "Year-over-Year Change (% / bps)"}
          </span>
          <span>&quot;—&quot; denotes unavailable / not disclosed (never zero-filled)</span>
        </div>

        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[var(--border-strong)] bg-[var(--bg-elevated)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
              <th className="sticky left-0 z-10 min-w-[260px] bg-[var(--bg-elevated)] px-4 py-2.5 font-bold">
                Line Item
              </th>
              {visibleRows.map((r) => {
                const isLatest = latestFy !== null && String(r.fiscal_year) === String(latestFy);
                return (
                  <th key={String(r.fiscal_year)} className="whitespace-nowrap px-3 py-2.5 text-right font-bold">
                    <span className="inline-flex items-center gap-1">
                      FY{String(r.fiscal_year)}
                      {isLatest && (
                        <span className="rounded bg-blue-100 px-1 py-0.5 text-[9px] font-bold text-blue-800">
                          LATEST
                        </span>
                      )}
                    </span>
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {filteredLines.map((def) => (
              <React.Fragment key={def.key}>
                {def.section && (
                  <tr className="bg-slate-50">
                    <td
                      colSpan={visibleRows.length + 1}
                      className="px-4 py-1.5 text-[10px] font-bold uppercase tracking-wider text-slate-600"
                    >
                      {def.section}
                    </td>
                  </tr>
                )}
                <tr
                  className={
                    def.isTotal
                      ? "border-t-2 border-[var(--border-strong)] bg-blue-50/40 font-bold"
                      : def.isSubtotal
                      ? "bg-slate-50/70 font-semibold"
                      : "hover:bg-[var(--bg-elevated)]/60"
                  }
                >
                  <td
                    className={`sticky left-0 z-10 bg-inherit px-4 py-2 ${
                      !def.isSubtotal && !def.isTotal ? "pl-6 text-[var(--text-secondary)]" : "text-[var(--text-primary)]"
                    }`}
                  >
                    <span>{def.label}</span>
                    {def.derived && (
                      <span className="ml-1.5 rounded border border-blue-200 bg-blue-50 px-1 py-0.5 text-[9px] font-semibold text-blue-700">
                        DERIVED
                      </span>
                    )}
                  </td>
                  {visibleRows.map((r, idx) => {
                    const globalIdx = rawHist.findIndex((x) => String(x.fiscal_year) === String(r.fiscal_year));
                    const prev = globalIdx > 0 ? rawHist[globalIdx - 1] : idx > 0 ? visibleRows[idx - 1] : null;
                    const cell = formatStatementCell(r, prev, def, mode, ccy);
                    return (
                      <td
                        key={`${def.key}-${String(r.fiscal_year)}`}
                        className={`whitespace-nowrap px-3 py-2 text-right tabular-nums ${
                          cell.isMissing
                            ? "text-[var(--text-muted)]"
                            : cell.isNegative
                            ? "text-rose-700"
                            : "text-[var(--text-primary)]"
                        }`}
                      >
                        {cell.text}
                      </td>
                    );
                  })}
                </tr>
              </React.Fragment>
            ))}
          </tbody>
        </table>
      </div>

      {/* Automated 3-Statement Reconciliation Panel */}
      <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div className="mb-3 flex items-center justify-between">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Automated 3-Statement Reconciliation Checks
            </h3>
            <p className="text-[11px] text-[var(--text-muted)]">
              Verifies cross-statement accounting identities on the latest reported period; discrepancies are flagged transparently.
            </p>
          </div>
          <EpistemicBadge label="FACT" />
        </div>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {reconciliations.map((rc) => {
            const Icon =
              rc.status === "reconciled" ? CheckCircle2 : rc.status === "discrepancy" ? AlertTriangle : Info;
            return (
              <div key={rc.id} className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] p-3 text-xs">
                <div className="flex items-center justify-between gap-2">
                  <span className="flex items-center gap-1.5 font-semibold text-[var(--text-primary)]">
                    <Icon
                      className={`h-3.5 w-3.5 shrink-0 ${
                        rc.status === "reconciled"
                          ? "text-emerald-700"
                          : rc.status === "discrepancy"
                          ? "text-rose-700"
                          : "text-slate-500"
                      }`}
                    />
                    {rc.name}
                  </span>
                  <StatusBadge status={rc.status} />
                </div>
                <div className="mt-2 grid grid-cols-3 gap-2 font-mono text-[11px]">
                  <div>
                    <div className="text-[10px] text-[var(--text-muted)]">{rc.lhsLabel}</div>
                    <div className="font-semibold text-[var(--text-primary)]">{rc.lhsValue}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[var(--text-muted)]">{rc.rhsLabel}</div>
                    <div className="font-semibold text-[var(--text-primary)]">{rc.rhsValue}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[var(--text-muted)]">Delta / Link</div>
                    <div className="font-semibold text-[var(--text-primary)]">{rc.diffLabel}</div>
                  </div>
                </div>
                <p className="mt-1.5 text-[11px] text-[var(--text-muted)]">{rc.note}</p>
              </div>
            );
          })}
        </div>
      </div>
        </>
      )}
    </div>
  );
}

export function ForecastsView({
  bundle,
  onNavigate,
}: {
  bundle: CompanyBundle;
  onNavigate?: (tab: ResearchTab) => void;
}) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const isBank = snap?.archetype === "banking";
  const [scenario, setScenario] = useState<"base" | "bull" | "bear">("base");
  const [stmtTab, setStmtTab] = useState<"income" | "balance" | "cashflow" | "fcff">("income");

  const gateFc = bundle.phase10.research_report?.metadata?.data_quality_gate?.financial_forecasts as
    | { status?: string; note?: string }
    | undefined;

  const fIncomeMap = {
    base: bundle.forecasts.forecast_base_income || [],
    bull: bundle.forecasts.forecast_bull_income || [],
    bear: bundle.forecasts.forecast_bear_income || [],
  };
  const fBalanceMap = {
    base: bundle.forecasts.forecast_base_balance || [],
    bull: bundle.forecasts.forecast_bull_balance || [],
    bear: bundle.forecasts.forecast_bear_balance || [],
  };
  const fCashflowMap = {
    base: bundle.forecasts.forecast_base_cashflow || [],
    bull: bundle.forecasts.forecast_bull_cashflow || [],
    bear: bundle.forecasts.forecast_bear_cashflow || [],
  };

  const rawIncome = fIncomeMap[scenario].length > 0 ? fIncomeMap[scenario] : fIncomeMap.base;
  const fcff = bundle.forecasts.forecast_base_fcff || [];
  const hist = bundle.financials.canonical_annual_history || [];

  const enrichedIncome = useMemo<Row[]>(() => {
    const getYr = (r: Row) => r.fiscal_year ?? r.year ?? r.Year ?? r.forecast_year ?? r.period ?? r["Unnamed: 0"];
    const sorted = [...rawIncome].sort((a, b) => Number(getYr(a) ?? 0) - Number(getYr(b) ?? 0));
    const lastHistRev = hist.length > 0 ? Number(hist[hist.length - 1]?.revenue ?? NaN) : NaN;
    return sorted.map((r, i) => {
      const yr = getYr(r);
      const rev = Number(r.revenue ?? NaN);
      const prevRev = i === 0 ? lastHistRev : Number(sorted[i - 1]?.revenue ?? NaN);
      const revGrowth =
        r.revenue_growth ?? r.growth ??
        (Number.isFinite(rev) && Number.isFinite(prevRev) && prevRev > 0 ? (rev - prevRev) / prevRev : null);
      const ebit = Number(r.ebit ?? r.operating_income ?? NaN);
      const ebitMargin =
        r.ebit_margin ?? (Number.isFinite(rev) && rev > 0 && Number.isFinite(ebit) ? ebit / rev : null);
      const gp = Number(r.gross_profit ?? NaN);
      const grossMargin =
        r.gross_margin ?? (Number.isFinite(rev) && rev > 0 && Number.isFinite(gp) ? gp / rev : null);
      return {
        ...r,
        fiscal_year: yr ?? `F+${i + 1}`,
        revenue_growth: revGrowth,
        gross_margin: grossMargin,
        ebit_margin: ebitMargin,
      };
    });
  }, [rawIncome, hist]);

  const activeRows =
    stmtTab === "income"
      ? enrichedIncome
      : stmtTab === "balance"
      ? fBalanceMap[scenario].length > 0
        ? fBalanceMap[scenario]
        : fBalanceMap.base
      : stmtTab === "cashflow"
      ? fCashflowMap[scenario].length > 0
        ? fCashflowMap[scenario]
        : fCashflowMap.base
      : fcff;

  const insights = useMemo(() => buildForecastInsights(enrichedIncome, hist, ccy), [enrichedIncome, hist, ccy]);

  const chartData = [
    ...hist.slice(-3).map((r) => ({
      period: `FY${r.fiscal_year} (Act)`,
      revenue: Number(r.revenue ?? 0),
      ebit: Number(r.operating_income ?? r.ebit ?? 0),
    })),
    ...enrichedIncome.map((r, i) => ({
      period: `FY${r.fiscal_year ?? `F+${i + 1}`} (Est)`,
      revenue: Number(r.revenue ?? 0),
      ebit: Number(r.ebit ?? r.operating_income ?? 0),
    })),
  ];

  const displayKeys = useMemo(() => {
    if (!activeRows.length) return [];
    const keys = Object.keys(activeRows[0]).filter((k) => k !== "scenario");
    const hasFy = keys.includes("fiscal_year");
    const yearFirst = hasFy ? ["fiscal_year"] : keys.filter((k) => k === "year" || k === "Year").slice(0, 1);
    const rest = keys
      .filter((k) => k !== "fiscal_year" && k !== "year" && k !== "Year" && k !== "Unnamed: 0")
      .slice(0, 9);
    return [...yearFirst, ...rest];
  }, [activeRows]);

  const cols: ColumnDef<Row>[] = displayKeys.map((k) => {
    const isFy = k === "fiscal_year" || k === "year" || k === "Year" || k === "Unnamed: 0";
    return {
      key: k,
      label: isFy ? "FY (Est.)" : humanizeMetricKey(k),
      align: isFy ? ("left" as const) : ("right" as const),
      render: (r: Row) => (isFy ? `FY${String(r[k] ?? "")}` : formatMetricByKey(k, r[k], ccy)),
    };
  });

  if (isBank && enrichedIncome.length === 0) {
    return (
      <div className="rounded-md border border-blue-200 bg-blue-50 p-5">
        <div className="flex items-center justify-between">
          <h3 className="text-sm font-bold text-blue-900">Banking Archetype — Residual Income Forecasting</h3>
          <EpistemicBadge label="MODEL ESTIMATE" />
        </div>
        <p className="mt-2 text-xs leading-relaxed text-blue-950">
          {snap?.company_name} uses a banking Residual Income / ROE-vs-Cost-of-Equity valuation framework rather than an
          industrial FCFF income forecast. The explicit 5-year book value, ROE, and residual income schedule is located
          in the Valuation Laboratory.
        </p>
        {onNavigate && (
          <button
            onClick={() => onNavigate("valuation")}
            className="mt-3 rounded border border-blue-300 bg-white px-3 py-1.5 text-xs font-semibold text-blue-800 hover:bg-blue-100"
          >
            Open Residual Income Schedule in Valuation →
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-4">
      {gateFc?.status === "missing" && enrichedIncome.length > 0 && (
        <div className="rounded-md border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
          <strong>Forecast Source Reconciliation:</strong> Forward 3-statement scenarios below are loaded directly from
          the upstream <code className="font-mono">forecasting/</code> module CSVs. (Note: Phase 10&apos;s frozen data-quality
          gate previously logged <code className="font-mono">financial_forecasts: missing</code> due to subdirectory naming.)
        </div>
      )}

      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-2">
          {(["base", "bull", "bear"] as const).map((sc) => (
            <button
              key={sc}
              onClick={() => setScenario(sc)}
              disabled={fIncomeMap[sc].length === 0 && sc !== "base"}
              className={`rounded px-3 py-1.5 text-xs font-semibold uppercase ${
                scenario === sc
                  ? "border border-blue-300 bg-blue-50 text-blue-800"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)] disabled:opacity-40"
              }`}
            >
              {sc} Case
            </button>
          ))}
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {(
            [
              { id: "income", label: "Income Forecast" },
              { id: "balance", label: "Balance Sheet Forecast" },
              { id: "cashflow", label: "Cash Flow Forecast" },
              ...(fcff.length > 0 ? [{ id: "fcff", label: "FCFF Schedule" }] : []),
            ] as { id: typeof stmtTab; label: string }[]
          ).map((t) => (
            <button
              key={t.id}
              onClick={() => setStmtTab(t.id)}
              className={`rounded px-2.5 py-1 text-xs font-medium ${
                stmtTab === t.id
                  ? "border border-slate-400 bg-slate-800 text-white"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
      </div>

      {chartData.length > 0 && (
        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                Historical Actuals vs. Forward Model Trajectory ({scenario.toUpperCase()} · {ccy}M)
              </h3>
              <p className="text-[11px] text-[var(--text-muted)]">
                Act = Filed Historical (FACT) · Est = Explicit Forecast Model (MODEL ESTIMATE)
              </p>
            </div>
            <EpistemicBadge label="MODEL ESTIMATE" />
          </div>
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="period" stroke="#475569" fontSize={11} />
                <YAxis stroke="#475569" fontSize={11} />
                <Tooltip
                  formatter={(v: unknown) => formatMillions(v, ccy)}
                  contentStyle={{ backgroundColor: "#ffffff", borderColor: "#cbd5e1", fontSize: 12, color: "#0f172a" }}
                />
                <Line type="monotone" dataKey="revenue" stroke="#1d4ed8" strokeWidth={2.5} name="Revenue" />
                <Line type="monotone" dataKey="ebit" stroke="#0f766e" strokeWidth={2.5} name="EBIT" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}

      <DataTable
        rows={activeRows}
        columns={cols}
        emptyMessage="No forecast schedule rows available for this scenario/statement."
      />

      <AnalyticalInsights insights={insights} title="Forecast Model Commentary" />
    </div>
  );
}
