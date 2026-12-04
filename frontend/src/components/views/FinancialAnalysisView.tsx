"use client";

import React, { useMemo, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Info } from "lucide-react";
import type { CompanyBundle } from "@/lib/types";
import { formatMetricByKey, formatMillions, formatMultiple, formatPct, humanizeMetricKey } from "@/lib/format";
import { generateStructuredInsights, type StructuredInsight } from "@/lib/insightEngine";
import { sortStatementsChronological, type Row } from "@/lib/statements";
import { EpistemicBadge } from "@/components/Badges";
import { DataTable, type ColumnDef } from "@/components/DataTable";

type AnalysisSubTab = "insights" | "growth" | "profitability" | "cashflow" | "working_capital" | "dupont";

const METRIC_DOCS: { metric: string; formula: string; unit: string; missing: string }[] = [
  { metric: "3-Step DuPont ROE", formula: "Net Margin × Asset Turnover × Equity Multiplier", unit: "%", missing: "N/A if Equity <= 0 or missing denominator" },
  { metric: "5-Step DuPont ROE", formula: "Tax Burden × Interest Burden × EBIT Margin × Asset Turnover × Equity Multiplier", unit: "%", missing: "N/A if Pretax or EBIT missing" },
  { metric: "Cash Conversion (CFO/NI)", formula: "Operating Cash Flow ÷ Net Income", unit: "x", missing: "N/A if Net Income <= 0" },
  { metric: "Cash Conversion Cycle (CCC)", formula: "DIO + DSO - DPO", unit: "days", missing: "N/A where Inventory/AR/AP averages unavailable" },
  { metric: "Net Debt / EBITDA", formula: "(Total Debt - Cash & Equivalents) ÷ EBITDA", unit: "x", missing: "N/A if EBITDA <= 0" },
];

export function FinancialAnalysisView({ bundle }: { bundle: CompanyBundle }) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const isBank = snap?.archetype === "banking";

  const [tab, setTab] = useState<AnalysisSubTab>("insights");
  const [catFilter, setCatFilter] = useState<string>("ALL");

  const hist = useMemo(
    () =>
      sortStatementsChronological(
        isBank ? bundle.financials.jpm_banking_history || [] : bundle.financials.canonical_annual_history || [],
      ),
    [isBank, bundle.financials],
  );
  const ratios = useMemo(
    () => sortStatementsChronological(isBank ? bundle.financials.banking_performance || [] : bundle.financials.performance_ratios || []),
    [isBank, bundle.financials],
  );
  const wc = useMemo(
    () => sortStatementsChronological(bundle.financials.performance_working_capital || []),
    [bundle.financials],
  );
  const dupont = useMemo(
    () => sortStatementsChronological(bundle.financials.performance_dupont || []),
    [bundle.financials],
  );
  const cfq = useMemo(
    () => sortStatementsChronological(bundle.financials.performance_cash_flow_quality || []),
    [bundle.financials],
  );

  const insights = useMemo(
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

  const categories = useMemo(
    () => ["ALL", ...Array.from(new Set(insights.map((i) => i.category)))],
    [insights],
  );

  const filteredInsights = useMemo(
    () => (catFilter === "ALL" ? insights : insights.filter((i) => i.category === catFilter)),
    [insights, catFilter],
  );

  const marginChartData = ratios.slice(-8).map((r) => ({
    fy: `FY${r.fiscal_year}`,
    gross: Number(r.gross_margin ?? 0) * 100,
    ebit: Number(r.ebit_margin ?? r.nim_on_avg_assets ?? 0) * 100,
    net: Number(r.net_margin ?? r.roe ?? 0) * 100,
  }));

  const cfChartData = hist.slice(-8).map((r) => ({
    fy: `FY${r.fiscal_year}`,
    cfo: Number(r.cfo ?? 0),
    netIncome: Number(r.net_income_continuing ?? r.net_income ?? r.net_income_common ?? 0),
  }));

  const wcChartData = wc.slice(-8).map((r) => ({
    fy: `FY${r.fiscal_year}`,
    dio: Number(r.dio ?? 0),
    dso: Number(r.dso ?? 0),
    dpo: Number(r.dpo ?? 0),
    ccc: Number(r.ccc ?? 0),
  }));

  const buildCols = (keys: string[], rows: Row[]): ColumnDef<Row>[] => {
    const present = keys.filter((k) => rows.some((r) => r[k] !== undefined));
    const eff = present.length > 0 ? present : rows.length > 0 ? Object.keys(rows[0]).slice(0, 10) : [];
    return eff.map((k) => ({
      key: k,
      label: k === "fiscal_year" ? "FY" : humanizeMetricKey(k),
      align: k === "fiscal_year" ? ("left" as const) : ("right" as const),
      render: (r: Row) => (k === "fiscal_year" ? `FY${String(r[k] ?? "")}` : formatMetricByKey(k, r[k], ccy)),
    }));
  };

  return (
    <div className="space-y-5">
      {/* Sub-navigation */}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3">
        <div className="flex flex-wrap gap-1.5">
          {(
            [
              { id: "insights", label: `Automatic Insights (${insights.length})` },
              { id: "profitability", label: isBank ? "Banking Performance" : "Profitability & Margins" },
              { id: "growth", label: "Growth & Expense Structure" },
              ...(!isBank
                ? [
                    { id: "cashflow", label: "Cash Flow Quality" },
                    { id: "working_capital", label: "Working Capital & Leverage" },
                    { id: "dupont", label: "DuPont ROE (3- & 5-Step)" },
                  ]
                : []),
            ] as { id: AnalysisSubTab; label: string }[]
          ).map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`rounded px-3 py-1.5 text-xs font-semibold ${
                tab === t.id
                  ? "border border-blue-300 bg-blue-50 text-blue-800"
                  : "border border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>
        <EpistemicBadge label="FACT" />
      </div>

      {tab === "insights" && (
        <div className="space-y-4">
          <div className="flex flex-wrap gap-1.5">
            {categories.map((cat) => (
              <button
                key={cat}
                onClick={() => setCatFilter(cat)}
                className={`rounded border px-2.5 py-1 text-[11px] font-medium ${
                  catFilter === cat
                    ? "border-blue-300 bg-blue-50 font-semibold text-blue-800"
                    : "border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]"
                }`}
              >
                {cat}
              </button>
            ))}
          </div>

          <div className="space-y-3">
            {filteredInsights.map((ins) => (
              <InsightCard key={ins.id} insight={ins} />
            ))}
          </div>
        </div>
      )}

      {tab === "profitability" && (
        <div className="space-y-4">
          <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
            <h3 className="mb-1 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              {isBank ? "Banking Net Interest Margin & ROE Trajectory (%)" : "Gross, EBIT & Net Margin Trajectory (%)"}
            </h3>
            <p className="mb-3 text-[11px] text-[var(--text-muted)]">
              Tracks multi-year margin expansion or compression to separate pricing power from operating cost absorption.
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={marginChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="fy" stroke="#475569" fontSize={11} />
                  <YAxis stroke="#475569" fontSize={11} unit="%" />
                  <Tooltip
                    formatter={(v: unknown) => `${Number(v).toFixed(1)}%`}
                    contentStyle={{ backgroundColor: "#ffffff", borderColor: "#cbd5e1", fontSize: 12 }}
                  />
                  {!isBank && <Line type="monotone" dataKey="gross" stroke="#1d4ed8" strokeWidth={2.5} name="Gross Margin %" />}
                  <Line type="monotone" dataKey="ebit" stroke="#0f766e" strokeWidth={2.5} name={isBank ? "NIM %" : "EBIT Margin %"} />
                  <Line type="monotone" dataKey="net" stroke="#b45309" strokeWidth={2} name={isBank ? "ROE %" : "Net Margin %"} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <DataTable
            rows={ratios}
            columns={buildCols(
              isBank
                ? ["fiscal_year", "nim_on_avg_assets", "nii_to_avg_loans", "cost_to_income_ratio", "provision_to_loans", "loans_to_deposits", "roe", "roa"]
                : ["fiscal_year", "gross_margin", "ebit_margin", "ebitda_margin", "net_margin", "sga_pct_revenue", "roe", "roa", "roic"],
              ratios,
            )}
          />
        </div>
      )}

      {tab === "growth" && (
        <div className="space-y-4">
          <DataTable
            rows={bundle.financials.performance_growth || ratios}
            columns={buildCols(
              Object.keys((bundle.financials.performance_growth || ratios)[0] || {}).slice(0, 9),
              bundle.financials.performance_growth || ratios,
            )}
          />
        </div>
      )}

      {tab === "cashflow" && (
        <div className="space-y-4">
          <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
            <h3 className="mb-1 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Operating Cash Flow vs. Net Income ({ccy}M)
            </h3>
            <p className="mb-3 text-[11px] text-[var(--text-muted)]">
              Persistent gaps where CFO trails Net Income signal working-capital absorption or elevated accrual intensity.
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={cfChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="fy" stroke="#475569" fontSize={11} />
                  <YAxis stroke="#475569" fontSize={11} />
                  <Tooltip
                    formatter={(v: unknown) => formatMillions(v, ccy)}
                    contentStyle={{ backgroundColor: "#ffffff", borderColor: "#cbd5e1", fontSize: 12 }}
                  />
                  <Bar dataKey="cfo" name="Operating Cash Flow" fill="#0f766e" radius={[3, 3, 0, 0]} />
                  <Bar dataKey="netIncome" name="Net Income" fill="#1d4ed8" radius={[3, 3, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <DataTable
            rows={cfq.length > 0 ? cfq : ratios}
            columns={buildCols(
              cfq.length > 0
                ? Object.keys(cfq[0]).slice(0, 9)
                : ["fiscal_year", "cfo_to_net_income", "fcf_margin", "capex_to_cfo"],
              cfq.length > 0 ? cfq : ratios,
            )}
          />
        </div>
      )}

      {tab === "working_capital" && (
        <div className="space-y-4">
          <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
            <h3 className="mb-1 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Working Capital Cycle: DIO, DSO, DPO & Cash Conversion Cycle (Days)
            </h3>
            <p className="mb-3 text-[11px] text-[var(--text-muted)]">
              CCC = DIO + DSO - DPO. Rising CCC indicates incremental cash tied up in inventory and receivables.
            </p>
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={wcChartData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="fy" stroke="#475569" fontSize={11} />
                  <YAxis stroke="#475569" fontSize={11} unit="d" />
                  <Tooltip
                    formatter={(v: unknown) => `${Number(v).toFixed(1)} days`}
                    contentStyle={{ backgroundColor: "#ffffff", borderColor: "#cbd5e1", fontSize: 12 }}
                  />
                  <Line type="monotone" dataKey="dio" stroke="#b45309" strokeWidth={2} name="DIO (days)" />
                  <Line type="monotone" dataKey="dso" stroke="#1d4ed8" strokeWidth={2} name="DSO (days)" />
                  <Line type="monotone" dataKey="dpo" stroke="#0f766e" strokeWidth={2} name="DPO (days)" />
                  <Line type="monotone" dataKey="ccc" stroke="#be123c" strokeWidth={2.5} name="CCC (days)" />
                </LineChart>
              </ResponsiveContainer>
            </div>
          </div>

          <DataTable
            rows={ratios.map((r) => ({ ...r, ...(wc.find((w) => String(w.fiscal_year) === String(r.fiscal_year)) || {}) }))}
            columns={buildCols(
              ["fiscal_year", "current_ratio", "quick_ratio", "net_debt_to_ebitda", "interest_coverage", "dio", "dso", "dpo", "ccc"],
              ratios,
            )}
          />
        </div>
      )}

      {tab === "dupont" && (
        <div className="space-y-4">
          {dupont.length > 0 && (
            <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
              <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                Latest FY{String(dupont[dupont.length - 1]?.fiscal_year ?? "")} 3-Step DuPont Equation
              </h3>
              <div className="mt-3 grid grid-cols-2 gap-3 md:grid-cols-4">
                <DupontCard
                  label="Net Profit Margin"
                  val={formatPct(dupont[dupont.length - 1]?.net_margin, 1)}
                  sub="Net Income ÷ Revenue (%)"
                />
                <DupontCard
                  label="× Asset Turnover"
                  val={formatMultiple(dupont[dupont.length - 1]?.asset_turnover, 2)}
                  sub="Revenue ÷ Avg/Ending Assets (x)"
                />
                <DupontCard
                  label="× Equity Multiplier"
                  val={formatMultiple(dupont[dupont.length - 1]?.equity_multiplier, 2)}
                  sub="Assets ÷ Equity (x)"
                />
                <DupontCard
                  label="= Return on Equity (ROE)"
                  val={formatPct(dupont[dupont.length - 1]?.roe_3step ?? dupont[dupont.length - 1]?.roe_direct, 1)}
                  sub="Exact 3-Step Product (%)"
                  highlight
                />
              </div>
            </div>
          )}

          <DataTable
            rows={dupont}
            columns={buildCols(
              [
                "fiscal_year",
                "net_margin",
                "asset_turnover",
                "equity_multiplier",
                "roe_3step",
                "tax_burden",
                "interest_burden",
                "ebit_margin",
                "roe_5step",
                "recon_error_3step",
              ],
              dupont,
            )}
          />
        </div>
      )}

      {/* Metric Methodology & Unit Dictionary */}
      <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <h3 className="mb-2 text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
          Analytical Metric Definitions, Units & Missing-Data Rules
        </h3>
        <DataTable
          rows={METRIC_DOCS as unknown as Row[]}
          columns={[
            { key: "metric", label: "Metric" },
            { key: "formula", label: "Formula (Numerator ÷ Denominator)" },
            { key: "unit", label: "Unit" },
            { key: "missing", label: "Missing-Data Treatment" },
          ]}
        />
      </div>
    </div>
  );
}

function InsightCard({ insight }: { insight: StructuredInsight }) {
  const border =
    insight.severity === "caution"
      ? "border-amber-300 bg-amber-50/40"
      : insight.severity === "positive"
      ? "border-emerald-300 bg-emerald-50/40"
      : "border-[var(--border-subtle)] bg-[var(--bg-panel)]";
  return (
    <div className={`rounded-md border p-4 ${border}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <span className="rounded border border-slate-300 bg-white px-2 py-0.5 text-[10px] font-bold uppercase text-slate-700">
            {insight.category}
          </span>
          <span
            className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase ${
              insight.materiality === "High"
                ? "bg-rose-100 text-rose-800"
                : "bg-slate-100 text-slate-700"
            }`}
          >
            {insight.materiality} Materiality
          </span>
          <span
            title={`Provenance: ${insight.sourceRef}`}
            className="inline-flex cursor-help items-center text-[var(--text-muted)] hover:text-[var(--text-primary)]"
          >
            <Info className="h-3.5 w-3.5" />
          </span>
        </div>
      </div>

      <h4 className="mt-2 text-sm font-bold text-[var(--text-primary)]">{insight.headline}</h4>
      <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">{insight.observation}</p>

      <div className="mt-3 grid grid-cols-1 gap-2 rounded border border-[var(--border-subtle)] bg-white/80 p-3 text-xs md:grid-cols-2">
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">Numerical Evidence</div>
          <div className="mt-0.5 font-mono text-[11px] text-[var(--text-primary)]">{insight.numericalEvidence}</div>
        </div>
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">Historical Comparison</div>
          <div className="mt-0.5 text-[11px] text-[var(--text-primary)]">{insight.historicalComparison}</div>
        </div>
      </div>

      <div className="mt-2.5 text-xs text-[var(--text-secondary)]">
        <strong className="text-[var(--text-primary)]">Why It Matters:</strong> {insight.financialSignificance}
      </div>

      <div className="mt-2.5 grid grid-cols-1 gap-3 text-xs md:grid-cols-2">
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-amber-800">
            Possible Explanations (Hypotheses)
          </div>
          <ul className="mt-1 ml-4 list-disc space-y-0.5 text-[var(--text-secondary)]">
            {insight.hypotheses.map((h, i) => (
              <li key={i}>{h}</li>
            ))}
          </ul>
        </div>
        <div>
          <div className="text-[10px] font-bold uppercase tracking-wider text-blue-800">
            Next Analyst Investigation Steps
          </div>
          <ul className="mt-1 ml-4 list-disc space-y-0.5 text-[var(--text-secondary)]">
            {insight.nextSteps.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}

function DupontCard({
  label,
  val,
  sub,
  highlight,
}: {
  label: string;
  val: string;
  sub: string;
  highlight?: boolean;
}) {
  return (
    <div
      className={`rounded border p-3 ${
        highlight ? "border-blue-300 bg-blue-50" : "border-[var(--border-subtle)] bg-[var(--bg-elevated)]"
      }`}
    >
      <div className="text-[11px] font-semibold text-[var(--text-muted)]">{label}</div>
      <div className={`mt-1 text-lg font-bold tabular-nums ${highlight ? "text-blue-800" : "text-[var(--text-primary)]"}`}>
        {val}
      </div>
      <div className="mt-0.5 text-[10px] text-[var(--text-muted)]">{sub}</div>
    </div>
  );
}
