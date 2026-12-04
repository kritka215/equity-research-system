"use client";

import React, { useMemo, useState } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CompanyBundle } from "@/lib/types";
import type { ResearchTab } from "@/components/SidebarNav";
import {
  formatCurrency,
  formatDays,
  formatMetricByKey,
  formatMillions,
  formatNum,
  formatPct,
  humanizeMetricKey,
  sanitizeLabel,
} from "@/lib/format";
import { buildValuationInsight } from "@/lib/analytics";
import { EpistemicBadge } from "@/components/Badges";
import { DataTable, type ColumnDef } from "@/components/DataTable";
import { AnalyticalInsights } from "@/components/AnalyticalInsights";
import { runMacroShock } from "@/lib/api";

type Row = Record<string, unknown>;

function firstNum(row: Row | undefined, keys: string[]): number | null {
  if (!row) return null;
  for (const k of keys) {
    const v = row[k];
    if (v !== undefined && v !== null && v !== "") {
      const n = Number(v);
      if (Number.isFinite(n)) return n;
    }
  }
  return null;
}

export function ValuationView({
  bundle,
  onNavigate,
}: {
  bundle: CompanyBundle;
  onNavigate?: (tab: ResearchTab) => void;
}) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const scens = bundle.phase10.scenario_analysis?.scenarios;
  const bridge = bundle.phase10.valuation_bridge;
  const asm = bundle.phase10.assumption_register || [];

  const sens =
    bundle.valuation_details.dcf_sensitivity_per_share ||
    bundle.valuation_details.dcf_sensitivity ||
    bundle.valuation_details.residual_income_sensitivity ||
    [];
  const compsImplied = bundle.valuation_details.comps_implied_value_per_share || [];
  const compsPeers = bundle.valuation_details.comps_peer_multiples || [];
  const dcfScenarioTable = bundle.valuation_details.dcf_scenario_valuation || [];
  const ri = bundle.valuation_details.residual_income_summary || [];
  const riSchedule = bundle.valuation_details.residual_income_schedule || [];
  const dcf = bundle.valuation_details.dcf_valuation_summary || bundle.valuation_details.dcf_summary || [];

  const valGate = bundle.phase10.research_report?.metadata?.data_quality_gate?.valuation_outputs as
    | { status?: string; note?: string }
    | undefined;
  const hasProvisionalIfrs16 = dcf.some((r) => String(r.status || "").includes("PROVISIONAL"));
  const isProvisional = valGate?.status === "available_with_caveats" || hasProvisionalIfrs16;

  const [asmClassFilter, setAsmClassFilter] = useState<string>("ALL");
  const [onlyIncorporated, setOnlyIncorporated] = useState<boolean>(false);

  const marketPrice = bridge?.market_price ?? null;
  const baseVal = scens?.base?.implied_value_per_share ?? bridge?.base_implied_value ?? null;
  const bearVal = scens?.bear?.implied_value_per_share ?? null;
  const bullVal = scens?.bull?.implied_value_per_share ?? null;
  const upsidePct =
    bridge?.base_vs_market_upside_pct ??
    (marketPrice && baseVal ? (baseVal - marketPrice) / marketPrice : null);
  const method = ri.length > 0 || snap?.archetype === "banking" ? "Residual Income" : "DCF";

  const valInsight = useMemo(
    () => buildValuationInsight(marketPrice, baseVal, bearVal, bullVal, method, ccy),
    [marketPrice, baseVal, bearVal, bullVal, method, ccy],
  );

  // Extract visual bridge components when available
  const summaryRow = (ri.length > 0 ? ri[0] : dcf[0]) as Row | undefined;
  const isRi = ri.length > 0;
  const pvExplicit = firstNum(summaryRow, ["pv_fcff", "pv_explicit_fcff", "pv_of_fcff", "pv_residual_income"]);
  const pvTerminal = firstNum(summaryRow, ["pv_terminal_value", "pv_tv", "pv_continuing_value"]);
  const evVal = firstNum(summaryRow, ["enterprise_value", "ev"]);
  const netDebtVal = firstNum(summaryRow, ["net_debt"]);
  const equityVal = firstNum(summaryRow, ["equity_value", "implied_equity_value", "total_intrinsic_equity_value"]);
  const waccVal = firstNum(summaryRow, ["wacc", "discount_rate", "cost_of_equity"]);
  const termGVal = firstNum(summaryRow, ["terminal_growth", "terminal_g", "perpetual_growth"]);

  const scenChart = scens
    ? [
        { name: "Bear", value: bearVal ?? 0 },
        { name: "Base", value: baseVal ?? 0 },
        { name: "Bull", value: bullVal ?? 0 },
        { name: "Market", value: marketPrice ?? 0 },
      ]
    : [];

  const filteredAssumptions = useMemo(() => {
    return asm.filter((a) => {
      if (asmClassFilter !== "ALL" && String(a.source_type || "").toUpperCase() !== asmClassFilter) {
        return false;
      }
      if (onlyIncorporated && !((a as unknown as Row).valuation_incorporated ?? a.valuation_impact)) return false;
      return true;
    });
  }, [asm, asmClassFilter, onlyIncorporated]);

  const formatSummaryCell = (k: string, val: unknown) => {
    const kl = k.toLowerCase();
    if (kl === "rf" || kl === "erp" || kl === "ke" || kl.includes("wacc") || kl.includes("growth") || kl.includes("cost_of_equity") || kl.includes("upside") || kl.includes("roe") || kl.includes("share") && !kl.includes("per_share") && !kl.includes("shares") || kl.includes("probability") || kl.includes("margin")) {
      return formatPct(val, 2);
    }
    if (kl.includes("beta")) return formatNum(val, 2);
    if (kl.includes("per_share") || kl.includes("price") || kl.includes("intrinsic_value")) {
      return formatCurrency(val, ccy);
    }
    if (kl.includes("shares")) return formatNum(val, 1);
    return typeof val === "number" ? formatMillions(val, ccy) : String(val ?? "N/A");
  };

  const summaryRows = isRi ? ri : dcf;
  const summaryCols: ColumnDef<Row>[] =
    summaryRows.length > 0
      ? Object.keys(summaryRows[0])
          .slice(0, 7)
          .map((k) => ({
            key: k,
            label: humanizeMetricKey(k),
            align: typeof summaryRows[0][k] === "number" ? ("right" as const) : ("left" as const),
            render: (r: Row) => formatSummaryCell(k, r[k]),
          }))
      : [];

  return (
    <div className="space-y-5">
      {isProvisional && (
        <div className="rounded-md border border-amber-300 bg-amber-50 p-3.5 text-xs text-amber-900">
          <div className="font-bold uppercase tracking-wide">
            Provisional Valuation Caveat ({hasProvisionalIfrs16 ? "PROVISIONAL_UNADJUSTED_IFRS16" : "Available with Caveats"})
          </div>
          <p className="mt-1 leading-relaxed">
            {valGate?.note || "Provisional valuation pending full lease-note or ERP disclosures."}{" "}
            {hasProvisionalIfrs16 &&
              "Compare the unadjusted Gordon Growth value against the Method A Diagnostic (CapEx + Lease = D&A) row in the DCF Model Summary below before forming an investment conclusion."}
          </p>
        </div>
      )}

      {/* 1. Valuation Overview */}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        <ValBox label="Bear Case" val={formatCurrency(bearVal, ccy)} sub="Downside Scenario" />
        <ValBox label="Base Case" val={formatCurrency(baseVal, ccy)} sub={method} highlight="blue" />
        <ValBox label="Bull Case" val={formatCurrency(bullVal, ccy)} sub="Upside Scenario" />
        <ValBox label="Market Price" val={formatCurrency(marketPrice, ccy)} sub="Reference Close" />
        <ValBox
          label="Base Upside / Downside"
          val={formatPct(upsidePct, 1, true)}
          sub={upsidePct !== null && upsidePct >= 0 ? "Implied Discount" : "Implied Premium"}
          highlight={upsidePct !== null ? (upsidePct >= 0 ? "emerald" : "rose") : undefined}
        />
      </div>

      {valInsight && <AnalyticalInsights insights={[valInsight]} title="Valuation Synthesis" />}

      {/* 2. Visual Valuation Bridge */}
      {(evVal !== null || equityVal !== null || pvExplicit !== null) && (
        <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              {isRi ? "Residual Income Valuation Bridge" : "DCF Enterprise-to-Equity Valuation Bridge"}
            </h3>
            <div className="flex items-center gap-3 text-xs text-[var(--text-muted)]">
              {waccVal !== null && (
                <span>
                  {isRi ? "Cost of Equity" : "WACC"}:{" "}
                  <strong className="font-mono text-[var(--text-primary)]">{formatPct(waccVal, 2)}</strong>
                </span>
              )}
              {termGVal !== null && (
                <span>
                  Terminal Growth: <strong className="font-mono text-[var(--text-primary)]">{formatPct(termGVal, 2)}</strong>
                </span>
              )}
              <EpistemicBadge label="MODEL ESTIMATE" />
            </div>
          </div>
          <div className="grid grid-cols-2 gap-2 md:grid-cols-5">
            {pvExplicit !== null && (
              <BridgeStep label={isRi ? "PV(Residual Income)" : "PV(Explicit FCFF)"} val={formatMillions(pvExplicit, ccy)} />
            )}
            {pvTerminal !== null && (
              <BridgeStep label={isRi ? "PV(Continuing Value)" : "PV(Terminal Value)"} val={formatMillions(pvTerminal, ccy)} />
            )}
            {evVal !== null && <BridgeStep label="Enterprise Value" val={formatMillions(evVal, ccy)} accent />}
            {netDebtVal !== null && <BridgeStep label="Less: Net Debt" val={formatMillions(netDebtVal, ccy)} />}
            {equityVal !== null && <BridgeStep label="Implied Equity Value" val={formatMillions(equityVal, ccy)} accent />}
          </div>
        </div>
      )}

      {/* 3. Scenario Comparison & Summary Table */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Scenario Valuation vs. Market Price ({ccy}/sh)
            </h3>
            <div className="flex items-center gap-2">
              {onNavigate && (
                <button
                  onClick={() => onNavigate("forecasts")}
                  className="text-[11px] text-blue-300 hover:underline"
                >
                  Inspect Forecast Drivers →
                </button>
              )}
              <EpistemicBadge label="MODEL ESTIMATE" />
            </div>
          </div>
          <div className="h-52 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={scenChart}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" stroke="#475569" fontSize={11} />
                <YAxis stroke="#475569" fontSize={11} />
                <Tooltip
                  formatter={(v: unknown) => formatCurrency(v, ccy)}
                  contentStyle={{ backgroundColor: "#ffffff", borderColor: "#cbd5e1", fontSize: 12, color: "#0f172a" }}
                />
                <Bar dataKey="value" fill="#1d4ed8" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <h3 className="mb-3 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            {isRi ? "Residual Income Model Summary" : "DCF Model Summary"}
          </h3>
          <DataTable rows={summaryRows} columns={summaryCols} />
        </div>
      </div>

      {/* 4. DCF Scenario Detail Table */}
      {dcfScenarioTable.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Scenario Parameter & Valuation Breakdown
          </h3>
          <DataTable
            rows={dcfScenarioTable}
            columns={Object.keys(dcfScenarioTable[0]).map((k) => ({
              key: k,
              label: humanizeMetricKey(k),
              align: typeof dcfScenarioTable[0][k] === "number" ? ("right" as const) : ("left" as const),
              render: (r: Row) => formatSummaryCell(k, r[k]),
            }))}
          />
        </div>
      )}

      {/* 5. Relative Valuation (Comps) */}
      {(compsImplied.length > 0 || compsPeers.length > 0) && (
        <div className="space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Relative Valuation — Comparable Multiples ({ccy}/sh)
            </h3>
            <EpistemicBadge label="MODEL ESTIMATE" />
          </div>
          {compsImplied.length > 0 && (
            <DataTable
              rows={compsImplied}
              columns={Object.keys(compsImplied[0]).map((k) => ({
                key: k,
                label: humanizeMetricKey(k),
                align: typeof compsImplied[0][k] === "number" ? ("right" as const) : ("left" as const),
                render: (r: Row) =>
                  typeof r[k] === "number" ? formatCurrency(r[k], ccy) : String(r[k] ?? "N/A"),
              }))}
            />
          )}
          {compsPeers.length > 0 && (
            <DataTable
              rows={compsPeers}
              columns={Object.keys(compsPeers[0])
                .slice(0, 9)
                .map((k) => ({
                  key: k,
                  label: humanizeMetricKey(k),
                  align: typeof compsPeers[0][k] === "number" ? ("right" as const) : ("left" as const),
                  render: (r: Row) => {
                    if (typeof r[k] !== "number") return String(r[k] ?? "N/A");
                    const kl = k.toLowerCase();
                    if (kl.includes("price")) return formatCurrency(r[k], ccy);
                    if (kl.includes("shares")) return formatNum(r[k], 1);
                    if (kl.includes("cap") || kl.includes("debt") || kl.includes("cash") || kl.includes("minority") || kl.includes("revenue") || kl.includes("ebitda")) {
                      return formatMillions(r[k], ccy);
                    }
                    return formatMetricByKey(k, r[k], ccy, "multiple");
                  },
                }))}
            />
          )}
        </div>
      )}

      {/* 6. Residual Income Schedule (Banking) */}
      {riSchedule.length > 0 && (
        <div>
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Forward Residual Income Schedule ({ccy}M)
          </h3>
          <DataTable
            rows={riSchedule}
            columns={Object.keys(riSchedule[0])
              .slice(0, 9)
              .map((k) => ({
                key: k,
                label: humanizeMetricKey(k),
                align: typeof riSchedule[0][k] === "number" && k !== "fiscal_year" ? ("right" as const) : ("left" as const),
                render: (r: Row) =>
                  k === "fiscal_year" || k === "year"
                    ? `FY${String(r[k] ?? "")}`
                    : formatMetricByKey(k, r[k], ccy),
              }))}
          />
        </div>
      )}

      {/* 7. Sensitivity Matrix */}
      {sens.length > 0 && (
        <div>
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Discount Rate & Terminal Growth Sensitivity ({ccy}/sh)
            </h3>
            <span className="text-[11px] text-[var(--text-muted)]">Green cells indicate implied value above current market price</span>
          </div>
          <DataTable
            rows={sens}
            columns={Object.keys(sens[0]).map((k) => ({
              key: k,
              label: k.toLowerCase().includes("wacc") || k.toLowerCase().includes("coe") ? humanizeMetricKey(k) : k,
              align: typeof sens[0][k] === "number" ? ("right" as const) : ("left" as const),
              render: (r: Row) => {
                const v = r[k];
                if (typeof v !== "number") return String(v ?? "N/A");
                if (k.toLowerCase().includes("wacc") || k.toLowerCase().includes("coe") || k.toLowerCase().includes("ke") || k.toLowerCase().includes("rate")) {
                  return formatPct(v, 2);
                }
                const aboveMkt = marketPrice !== null && v > marketPrice;
                return (
                  <span className={aboveMkt ? "font-semibold text-emerald-700" : "text-[var(--text-primary)]"}>
                    {formatCurrency(v, ccy)}
                  </span>
                );
              },
            }))}
          />
        </div>
      )}

      {/* 8. Valuation Reconciliation Note */}
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3 text-xs text-[var(--text-secondary)]">
        <strong className="text-[var(--text-primary)]">Valuation Reconciliation Note:</strong> Base intrinsic value (
        {formatCurrency(baseVal, ccy)}) reflects the integrated Phase 10{" "}
        <code className="font-mono text-blue-300">{method}</code> bridge using point-in-time frozen model parameters as of{" "}
        {bundle.phase10.research_report?.metadata?.valuation_date || "report date"}. Relative multiples above are shown separately as market cross-checks and are not
        blended unless explicitly stated in the model weighting.
      </div>

      {/* 9. Assumption Register */}
      <div className="space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Assumption Register ({filteredAssumptions.length} of {asm.length} records)
            </h3>
            <p className="text-[11px] text-[var(--text-muted)]">
              Tracks epistemic classification, macro transmission linkage, and whether each assumption is incorporated into valuation.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5">
            {["ALL", "FACT", "MODEL ESTIMATE", "ANALYST JUDGMENT"].map((cls) => (
              <button
                key={cls}
                onClick={() => setAsmClassFilter(cls)}
                className={`rounded border px-2.5 py-1 text-[11px] font-medium ${
                  asmClassFilter === cls
                    ? "border-blue-300 bg-blue-50 font-semibold text-blue-800"
                    : "border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]"
                }`}
              >
                {cls}
              </button>
            ))}
            <button
              onClick={() => setOnlyIncorporated((v) => !v)}
              className={`rounded border px-2.5 py-1 text-[11px] font-medium ${
                onlyIncorporated
                  ? "border-emerald-300 bg-emerald-50 font-semibold text-emerald-800"
                  : "border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]"
              }`}
            >
              {onlyIncorporated ? "Valuation-Incorporated Only ✓" : "Filter: Valuation-Incorporated"}
            </button>
          </div>
        </div>
        <DataTable
          rows={filteredAssumptions as unknown as Row[]}
          searchable
          columns={[
            { key: "assumption_id", label: "ID" },
            { key: "assumption_name", label: "Assumption" },
            { key: "source_type", label: "Class", render: (r) => <EpistemicBadge label={String(r.source_type)} /> },
            {
              key: "base_case_value",
              label: "Base Value",
              align: "right",
              render: (r) => {
                const u = String(r.unit || "").toLowerCase();
                const raw = Number(r.base_case_value);
                if (u.includes("%") || u.includes("pct") || u.includes("rate")) {
                  if (Number.isFinite(raw) && Math.abs(raw) > 1) return `${raw.toFixed(2)}%`;
                  return formatPct(r.base_case_value, 2);
                }
                return `${formatNum(r.base_case_value, 3)} ${r.unit || ""}`.trim();
              },
            },
            {
              key: "valuation_incorporated",
              label: "In Valuation",
              render: (r) => (
                <span
                  className={`rounded px-1.5 py-0.5 text-[10px] font-semibold ${
                    r.valuation_incorporated ? "bg-emerald-100 text-emerald-800" : "bg-slate-200 text-slate-700"
                  }`}
                >
                  {r.valuation_incorporated ? "YES" : "NO"}
                </span>
              ),
            },
            {
              key: "affected_model_fields",
              label: "Affected Fields",
              render: (r) => (
                <span className="font-mono text-[11px] text-[var(--text-secondary)]">
                  {Array.isArray(r.affected_model_fields) && r.affected_model_fields.length > 0
                    ? (r.affected_model_fields as string[]).join(", ")
                    : String(r.model_variable || "—")}
                </span>
              ),
            },
            { key: "source_reference", label: "Source" },
            { key: "valuation_impact", label: "Valuation & Macro Link" },
          ]}
        />
      </div>
    </div>
  );
}

function ValBox({
  label,
  val,
  sub,
  highlight,
}: {
  label: string;
  val: string;
  sub?: string;
  highlight?: "blue" | "emerald" | "rose";
}) {
  const color =
    highlight === "emerald"
      ? "text-emerald-700"
      : highlight === "rose"
      ? "text-rose-700"
      : highlight === "blue"
      ? "text-blue-800"
      : "text-[var(--text-primary)]";
  return (
    <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3">
      <div className="text-[11px] text-[var(--text-muted)]">{label}</div>
      <div className={`mt-1 text-base font-bold tabular-nums ${color}`}>{val}</div>
      {sub && <div className="mt-0.5 text-[10px] text-[var(--text-muted)]">{sub}</div>}
    </div>
  );
}

function BridgeStep({ label, val, accent }: { label: string; val: string; accent?: boolean }) {
  return (
    <div
      className={`rounded border p-2.5 ${
        accent
          ? "border-blue-500/40 bg-blue-600/10"
          : "border-[var(--border-subtle)] bg-[var(--bg-elevated)]"
      }`}
    >
      <div className="text-[10px] uppercase tracking-wider text-[var(--text-muted)]">{label}</div>
      <div className="mt-1 text-sm font-bold tabular-nums text-[var(--text-primary)]">{val}</div>
    </div>
  );
}

type IndustrySubTab = "overview_peers" | "segments" | "macro_risk" | "sources";

function formatBridgeVal(driverName: unknown, val: unknown, ccy: string): string {
  if (val === null || val === undefined || val === "") return "N/A";
  const num = Number(val);
  if (!Number.isFinite(num)) return String(val);
  const d = String(driverName || "").toLowerCase();
  if (d.includes("dio") || d.includes("dso") || d.includes("dpo") || d.includes("ccc") || d.includes("days")) {
    return formatDays(num, 1);
  }
  if (d.includes("margin") || d.includes("growth") || d.includes("pct") || d.includes("rate")) {
    return formatPct(num, 2);
  }
  return formatMillions(num, ccy);
}

function shortenShareBasis(raw: unknown): { short: string; full: string } {
  const full = String(raw || "N/A");
  const lower = full.toLowerCase();
  if (lower.includes("homogeneous group sample")) return { short: "Group Sample Only", full };
  if (lower.includes("selected public-company sample")) return { short: "Sample Share Only", full };
  return { short: full.length > 28 ? `${full.slice(0, 26)}…` : full, full };
}

export function IndustryView({ bundle }: { bundle: CompanyBundle }) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const ind = bundle.industry || {};
  const cross = ind.cross_industry_comparison || [];

  const [subTab, setSubTab] = useState<IndustrySubTab>("overview_peers");
  const [peerTickerFilter, setPeerTickerFilter] = useState<string>("ALL");
  const [peerGroupFilter, setPeerGroupFilter] = useState<string>("ALL");
  const [peerFyFilter, setPeerFyFilter] = useState<string>("ALL");

  // Reconcile full peer universe across configured snapshot + peer matrices
  const allPeerTickers = useMemo(() => {
    const set = new Set<string>(snap?.peers || []);
    const sources = [
      ...(ind.competitive_positioning_matrix || []),
      ...(ind.brand_pricing_proxies || []),
      ...(ind.tech_peer_benchmarking || []),
      ...(ind.fmcg_peer_benchmarking || []),
    ];
    for (const r of sources) {
      const tk = String(r.ticker || "").trim();
      if (tk && tk !== snap?.ticker) set.add(tk);
    }
    return Array.from(set);
  }, [snap, ind]);

  // Pivot long EAV normalized_peer_financials into 1 clean row per (ticker, fiscal_year)
  const pivotedPeers = useMemo(() => {
    const raw = (ind.normalized_peer_financials || []) as Row[];
    if (!raw.length) return [];
    const byKey = new Map<string, Row>();
    for (const r of raw) {
      const tk = String(r.ticker || "");
      const fy = String(r.fiscal_year || "");
      if (!tk || !fy) continue;
      const mapKey = `${tk}__${fy}`;
      if (!byKey.has(mapKey)) {
        byKey.set(mapKey, {
          ticker: tk,
          peer_group: r.peer_group,
          fiscal_year: Number(fy),
          accounting_basis: r.accounting_basis,
          comparability_flag: r.comparability_flag,
        });
      }
      const target = byKey.get(mapKey)!;
      const mName = String(r.metric_name || "").toLowerCase();
      if (mName) {
        target[mName] = r.value_usd_m ?? r.value_local_m;
      }
    }
    return Array.from(byKey.values()).sort(
      (a, b) => Number(b.fiscal_year) - Number(a.fiscal_year) || String(a.ticker).localeCompare(String(b.ticker)),
    );
  }, [ind.normalized_peer_financials]);

  const peerTickersAvail = useMemo(
    () => ["ALL", ...Array.from(new Set(pivotedPeers.map((r) => String(r.ticker))))],
    [pivotedPeers],
  );
  const peerGroupsAvail = useMemo(
    () => ["ALL", ...Array.from(new Set(pivotedPeers.map((r) => String(r.peer_group || "")).filter(Boolean)))],
    [pivotedPeers],
  );
  const peerFysAvail = useMemo(
    () => ["ALL", ...Array.from(new Set(pivotedPeers.map((r) => String(r.fiscal_year))))],
    [pivotedPeers],
  );

  const filteredPivotedPeers = useMemo(() => {
    return pivotedPeers.filter((r) => {
      if (peerTickerFilter !== "ALL" && String(r.ticker) !== peerTickerFilter) return false;
      if (peerGroupFilter !== "ALL" && String(r.peer_group) !== peerGroupFilter) return false;
      if (peerFyFilter !== "ALL" && String(r.fiscal_year) !== peerFyFilter) return false;
      return true;
    });
  }, [pivotedPeers, peerTickerFilter, peerGroupFilter, peerFyFilter]);

  const OVERVIEW_KEYS = new Set([
    "competitive_positioning_matrix",
    "brand_pricing_proxies",
    "group_sample_share",
    "market_share_universe",
    "peer_financial_benchmarking",
    "peer_group_summary",
    "tech_economics",
    "tech_peer_benchmarking",
    "fmcg_economics",
    "fmcg_peer_benchmarking",
  ]);
  const SEGMENT_KEYS = new Set([
    "nke_segment_economics",
    "nke_segment_reconciliation",
    "ads_segment_disclosures",
    "supply_chain_exposure",
    "tariff_sensitivity_scenarios",
    "hul_input_cost_sensitivity",
    "hul_annual_report_reconciliation",
    "msft_segment_limitations",
    "hul_disclosure_limitations",
  ]);
  const MACRO_RISK_KEYS = new Set([
    "industry_overview_macro",
    "forecast_bridge",
    "industry_risk_register",
  ]);
  const SOURCE_KEYS = new Set([
    "industry_evidence_register",
    "industry_source_register",
    "stage1_missing_data_report",
    "stage1_fx_audit",
    "stage1_source_register",
  ]);

  const renderDynamicIndustryTable = (k: string, rows: Row[]) => {
    if (!rows.length) return null;
    const keys = Object.keys(rows[0]);
    // Ensure fiscal_year / year is always included even if beyond index 8
    const selectedKeys =
      k === "market_share_universe"
        ? [
            "ticker",
            "fiscal_year",
            "peer_group",
            "revenue_usd_m",
            "tracked_universe_share",
            "tracked_universe_hhi",
            "share_basis",
            "tam_share_status",
          ].filter((col) => keys.includes(col))
        : k === "forecast_bridge"
        ? [
            "bridge_id",
            "target_scenario",
            "driver_name",
            "fiscal_years",
            "phase2_baseline_value",
            "proposed_adjustment",
            "proposed_new_value",
            "confidence",
            "rationale",
          ].filter((col) => keys.includes(col))
        : keys.slice(0, 9);

    const cols: ColumnDef<Row>[] = selectedKeys.map((col) => {
      const isNum = typeof rows[0][col] === "number" && col !== "fiscal_year" && col !== "year" && col !== "fiscal_years";
      return {
        key: col,
        label: humanizeMetricKey(col),
        align: isNum ? ("right" as const) : ("left" as const),
        render: (r: Row) => {
          if (col === "share_basis") {
            const { short, full } = shortenShareBasis(r[col]);
            return (
              <span
                title={full}
                className="inline-block cursor-help rounded border border-slate-300 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-700"
              >
                {short}
              </span>
            );
          }
          if (
            k === "peer_group_summary" &&
            ["median", "q1", "q3"].includes(col) &&
            typeof r[col] === "number"
          ) {
            return formatMetricByKey(String(r.metric || ""), r[col], ccy);
          }
          if (
            k === "forecast_bridge" &&
            ["phase2_baseline_value", "proposed_adjustment", "proposed_new_value", "uncertainty_low", "uncertainty_high"].includes(col)
          ) {
            return formatBridgeVal(r.driver_name, r[col], ccy);
          }
          if (col === "fiscal_year" || col === "fiscal_years" || col === "year") {
            return r[col] !== null && r[col] !== undefined ? `FY${Math.round(Number(r[col]))}` : "N/A";
          }
          if (typeof r[col] === "number") {
            return formatMetricByKey(col, r[col], ccy);
          }
          if (["peer_group", "dimension", "accounting_basis", "primary_category", "metric"].includes(col)) {
            return sanitizeLabel(String(r[col] ?? "N/A"));
          }
          return String(r[col] ?? "N/A");
        },
      };
    });

    return (
      <div key={k} className="space-y-2">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            {humanizeMetricKey(k)} ({rows.length})
          </h3>
          {(k === "group_sample_share" || k === "market_share_universe") && (
            <span className="text-[11px] text-[var(--text-muted)]">
              Hover share-basis badges for full sample disclaimer · HHI shown as 0–10,000 index
            </span>
          )}
        </div>
        <DataTable rows={rows} columns={cols} searchable={rows.length > 10} maxRows={40} />
      </div>
    );
  };

  const tabDefs: { id: IndustrySubTab; label: string }[] = [
    { id: "overview_peers", label: "Overview & Peers" },
    { id: "segments", label: "Segment Economics" },
    { id: "macro_risk", label: "Macro & Risk Register" },
    { id: "sources", label: "Sources & Evidence" },
  ];

  const activeKeys = Object.keys(ind).filter((k) => {
    if (k === "cross_industry_comparison" || k === "normalized_peer_financials") return false;
    if (subTab === "overview_peers") return OVERVIEW_KEYS.has(k);
    if (subTab === "segments") return SEGMENT_KEYS.has(k);
    if (subTab === "macro_risk") return MACRO_RISK_KEYS.has(k);
    if (subTab === "sources") return SOURCE_KEYS.has(k);
    return false;
  });

  // Compute 6 dynamic "Key Takeaways at a Glance" cards strictly from loaded bundle data
  const takeaways = useMemo(() => {
    const cards: { title: string; metric: string; detail: string; tone: "blue" | "emerald" | "amber" }[] = [];
    const isBank = snap?.archetype === "banking";
    const hist = [...(isBank ? bundle.financials.jpm_banking_history || [] : bundle.financials.canonical_annual_history || [])].sort(
      (a, b) => Number(a.fiscal_year ?? 0) - Number(b.fiscal_year ?? 0),
    );
    const ratios = [...(isBank ? bundle.financials.banking_performance || [] : bundle.financials.performance_ratios || [])].sort(
      (a, b) => Number(a.fiscal_year ?? 0) - Number(b.fiscal_year ?? 0),
    );
    const latestH = hist[hist.length - 1];
    const prevH = hist[hist.length - 2];
    const prev2H = hist[hist.length - 3];
    const latestR = ratios[ratios.length - 1];
    const prevR = ratios[ratios.length - 2];

    // 1. Scale vs. Share Shift
    const msRows = ((ind.market_share_universe || []) as Row[])
      .filter((r) => String(r.ticker || "").toUpperCase() === (snap?.ticker || bundle.ticker).toUpperCase())
      .sort((a, b) => Number(a.fiscal_year ?? 0) - Number(b.fiscal_year ?? 0));
    if (msRows.length >= 2) {
      const firstMs = msRows[0];
      const lastMs = msRows[msRows.length - 1];
      cards.push({
        title: "Scale vs. Share Shift",
        metric: `${formatMillions(lastMs.revenue_usd_m, "USD")} (FY${lastMs.fiscal_year})`,
        detail: `${snap?.ticker} leads peer scale, with tracked-universe share moving from ${formatPct(firstMs.tracked_universe_share, 1)} (FY${firstMs.fiscal_year}) to ${formatPct(lastMs.tracked_universe_share, 1)} (FY${lastMs.fiscal_year}).`,
        tone: Number(lastMs.tracked_universe_share) < Number(firstMs.tracked_universe_share) ? "amber" : "emerald",
      });
    } else if (latestH) {
      cards.push({
        title: "Operating Scale",
        metric: formatMillions(latestH.revenue ?? latestH.net_interest_income, ccy),
        detail: `Latest annual scale in FY${latestH.fiscal_year} (${sanitizeLabel(snap?.archetype || snap?.sector)}).`,
        tone: "blue",
      });
    }

    // 2. Trajectory / Stabilization
    if (latestH && prevH) {
      const revL = Number(latestH.revenue ?? latestH.net_interest_income ?? NaN);
      const revP = Number(prevH.revenue ?? prevH.net_interest_income ?? NaN);
      const revP2 = Number(prev2H?.revenue ?? prev2H?.net_interest_income ?? NaN);
      const yoyP = Number.isFinite(revP) && Number.isFinite(revP2) && revP2 > 0 ? (revP - revP2) / revP2 : null;
      const ebitL = Number(latestH.operating_income ?? latestH.net_income_common ?? NaN);
      const ebitP = Number(prevH.operating_income ?? prevH.net_income_common ?? NaN);
      cards.push({
        title: `FY${prevH.fiscal_year}–FY${latestH.fiscal_year} Trajectory`,
        metric: `${formatMillions(revL, ccy)} (FY${latestH.fiscal_year})`,
        detail: `${prev2H && yoyP !== null ? `Moved from ${formatMillions(revP2, ccy)} (FY${prev2H.fiscal_year}) to ${formatMillions(revP, ccy)} (${formatPct(yoyP, 2, true)} YoY) and ` : ""}settled at ${formatMillions(revL, ccy)} in FY${latestH.fiscal_year}${Number.isFinite(ebitL) && Number.isFinite(ebitP) ? ` (${isBank ? "Net Income" : "EBIT"} ${formatMillions(ebitL, ccy)} vs. ${formatMillions(ebitP, ccy)})` : ""}.`,
        tone: revL >= revP ? "emerald" : "amber",
      });
    }

    // 3. Margin Comparison vs. Peers
    const proxies = (ind.brand_pricing_proxies || []) as Row[];
    const subjProxy = proxies.find((p) => String(p.ticker || "").toUpperCase() === (snap?.ticker || "").toUpperCase());
    if (subjProxy && proxies.length > 1) {
      const topPeers = proxies
        .filter((p) => String(p.ticker || "").toUpperCase() !== (snap?.ticker || "").toUpperCase())
        .sort((a, b) => Number(b.fy25_gross_margin ?? 0) - Number(a.fy25_gross_margin ?? 0))
        .slice(0, 3);
      cards.push({
        title: "Margin Gap vs. Specialists",
        metric: `${formatPct(subjProxy.fy25_gross_margin, 1)} GM / ${formatPct(subjProxy.fy25_ebit_margin, 1)} EBIT`,
        detail: `FY25 GM (${formatPct(subjProxy.fy25_gross_margin, 1)} vs. ${formatPct(subjProxy.gm_5y_mean, 1)} 5Y mean) trails ${topPeers.map((p) => `${p.ticker} (${formatPct(p.fy25_gross_margin, 1)} / ${formatPct(p.fy25_ebit_margin, 1)})`).join(", ")}.`,
        tone: "amber",
      });
    } else if (latestR) {
      cards.push({
        title: "Profitability Posture",
        metric: isBank ? `${formatPct(latestR.nim_on_avg_assets, 2)} NIM` : `${formatPct(latestR.gross_margin, 1)} GM / ${formatPct(latestR.ebit_margin, 1)} EBIT`,
        detail: `Latest FY${latestR.fiscal_year} return on equity stood at ${formatPct(latestR.roe, 1)}.`,
        tone: "blue",
      });
    }

    // 4. SG&A & Inventory Efficiency
    if (subjProxy) {
      const slowerPeers = proxies
        .filter((p) => Number(p.fy25_dio_days ?? 0) > Number(subjProxy.fy25_dio_days ?? 0))
        .slice(0, 2);
      cards.push({
        title: "SG&A & Inventory Efficiency",
        metric: `${formatDays(subjProxy.fy25_dio_days, 1)} DIO · ${formatPct(subjProxy.fy25_sga_pct_rev, 1)} SG&A`,
        detail: `SG&A is ${formatPct(subjProxy.fy25_sga_pct_rev, 1)} of revenue and DIO is ${formatDays(subjProxy.fy25_dio_days, 1)}${slowerPeers.length ? ` — faster than ${slowerPeers.map((p) => `${p.ticker} (${formatDays(p.fy25_dio_days, 1)})`).join(" and ")}` : ""}.`,
        tone: "emerald",
      });
    } else if (latestR) {
      cards.push({
        title: "Balance Sheet & Efficiency",
        metric: isBank ? `${formatPct(latestR.cost_to_income_ratio, 1)} Cost/Inc` : `${formatNum(latestR.asset_turnover, 2)}x Turnover`,
        detail: isBank
          ? `Loans-to-deposits stood at ${formatPct(latestR.loans_to_deposits, 1)} in FY${latestR.fiscal_year}.`
          : `Current ratio at ${formatNum(latestR.current_ratio, 2)}x with Net Debt/EBITDA of ${formatNum(latestR.net_debt_to_ebitda, 2)}x.`,
        tone: "blue",
      });
    }

    // 5. Cash Flow & Valuation Context
    const bridge = bundle.phase10.valuation_bridge;
    const dcf0 = (bundle.valuation_details.dcf_valuation_summary || bundle.valuation_details.dcf_summary || [])[0] as Row | undefined;
    const cfRef = prevR && latestR?.cfo_to_net_income == null ? prevR : latestR;
    const mktP = snap?.market_price ?? bridge?.market_price;
    const baseV = bridge?.base_implied_value;
    if (baseV != null || cfRef) {
      cards.push({
        title: "Cash Flow & Valuation Context",
        metric: `${formatCurrency(baseV, ccy)} Base vs. ${formatCurrency(mktP, ccy)}`,
        detail: `${cfRef?.cfo_to_net_income != null ? `${formatNum(cfRef.cfo_to_net_income, 2)}x CFO/NI conversion` : ""}${cfRef?.roic != null ? ` and ${formatPct(cfRef.roic, 2)} ROIC` : ""}; base value (${dcf0?.wacc != null ? `${formatPct(dcf0.wacc, 2)} WACC` : "model"}) vs. market price as of ${snap?.market_price_date || "report date"}.`,
        tone: baseV != null && mktP != null && baseV > mktP ? "emerald" : "blue",
      });
    }

    // 6. Accounting & Calendar Caveats
    cards.push({
      title: "Accounting & Calendar Caveats",
      metric: sanitizeLabel(snap?.accounting_standard || "us_gaap"),
      detail: isBank
        ? "Banking statements follow US GAAP bank reporting; industrial EBITDA and FCFF multiples are excluded."
        : "US GAAP (ASC 842) vs. IFRS 16 / Ind AS 116 lease capitalization and staggered fiscal year-ends require caution on raw EBITDA and cross-market multiples.",
      tone: "amber",
    });

    return cards.slice(0, 6);
  }, [bundle, ind, snap, ccy]);

  return (
    <div className="space-y-4">
      {/* Header Summary with Reconciled Peer List */}
      <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            Industry & Competitive Positioning
          </h3>
          <span className="text-[11px] text-[var(--text-muted)]">
            {sanitizeLabel(snap?.sector)} · {sanitizeLabel(snap?.archetype)}
          </span>
        </div>
        <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-[var(--text-secondary)]">
          <span>Tracked Peer Universe:</span>
          {allPeerTickers.length > 0 ? (
            allPeerTickers.map((tk) => (
              <span
                key={tk}
                className="rounded border border-slate-300 bg-slate-100 px-2 py-0.5 font-mono text-[11px] font-semibold text-slate-800"
              >
                {tk}
              </span>
            ))
          ) : (
            <span>None configured</span>
          )}
        </div>
      </div>

      {/* Sub-Navigation */}
      <div className="flex flex-wrap gap-1.5">
        {tabDefs.map((t) => (
          <button
            key={t.id}
            onClick={() => setSubTab(t.id)}
            className={`rounded-md px-3 py-1.5 text-xs font-semibold ${
              subTab === t.id
                ? "border border-blue-300 bg-blue-50 text-blue-800"
                : "border border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Key Takeaways at a Glance (6-Card Summary Grid) */}
      {takeaways.length > 0 && (
        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Key Takeaways at a Glance
            </h3>
            <span className="text-[11px] text-[var(--text-muted)]">
              Computed from loaded financials, peer benchmarking &amp; valuation
            </span>
          </div>
          <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
            {takeaways.map((c, idx) => (
              <div
                key={idx}
                className={`rounded border p-3 ${
                  c.tone === "emerald"
                    ? "border-emerald-200 bg-emerald-50/40"
                    : c.tone === "amber"
                    ? "border-amber-200 bg-amber-50/40"
                    : "border-[var(--border-subtle)] bg-[var(--bg-elevated)]"
                }`}
              >
                <div className="text-[10px] font-bold uppercase tracking-wider text-[var(--text-muted)]">
                  {idx + 1}. {c.title}
                </div>
                <div className="mt-1 text-sm font-bold text-[var(--text-primary)] tabular-nums">{c.metric}</div>
                <p className="mt-1 text-xs leading-relaxed text-[var(--text-secondary)]">{c.detail}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {subTab === "segments" && (
        <div className="rounded-md border border-blue-200 bg-blue-50 p-3 text-xs text-blue-900">
          <strong>Segment Data & Reconciliation Note:</strong> Segment figures reflect SEC/exchange footnote disclosures.
          &quot;N/A&quot; or &quot;unavailable&quot; entries denote undisclosed EBIT/revenue splits, and small differences
          between segment sums and consolidated revenue reflect unallocated corporate/hedging items.
        </div>
      )}

      {activeKeys.map((k) => renderDynamicIndustryTable(k, (ind[k] || []) as Row[]))}

      {/* Deduplicated & Pivoted Normalized Peer Financials */}
      {subTab === "overview_peers" && pivotedPeers.length > 0 && (
        <div className="space-y-3 rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                Normalized Peer Financials — Deduplicated Annual Panel ({filteredPivotedPeers.length} rows)
              </h3>
              <p className="text-[11px] text-[var(--text-muted)]">
                Pivoted to one row per Ticker and Fiscal Year (USD Millions); filter by Ticker, Peer Group, or Fiscal Year.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <select
                value={peerTickerFilter}
                onChange={(e) => setPeerTickerFilter(e.target.value)}
                className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-1 text-xs"
              >
                {peerTickersAvail.map((t) => (
                  <option key={t} value={t}>
                    Ticker: {t}
                  </option>
                ))}
              </select>
              <select
                value={peerGroupFilter}
                onChange={(e) => setPeerGroupFilter(e.target.value)}
                className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-1 text-xs"
              >
                {peerGroupsAvail.map((g) => (
                  <option key={g} value={g}>
                    Group: {g === "ALL" ? "ALL" : sanitizeLabel(g)}
                  </option>
                ))}
              </select>
              <select
                value={peerFyFilter}
                onChange={(e) => setPeerFyFilter(e.target.value)}
                className="rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] px-2 py-1 text-xs"
              >
                {peerFysAvail.map((y) => (
                  <option key={y} value={y}>
                    {y === "ALL" ? "FY: ALL" : `FY${y}`}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <DataTable
            rows={filteredPivotedPeers}
            maxRows={30}
            columns={[
              { key: "ticker", label: "Ticker" },
              { key: "fiscal_year", label: "FY", render: (r) => `FY${String(r.fiscal_year)}` },
              { key: "peer_group", label: "Peer Group", render: (r) => sanitizeLabel(String(r.peer_group ?? "N/A")) },
              { key: "accounting_basis", label: "Basis", render: (r) => sanitizeLabel(String(r.accounting_basis ?? "N/A")) },
              { key: "revenue", label: "Revenue ($M)", align: "right", render: (r) => formatMillions(r.revenue, "USD") },
              { key: "gross_profit", label: "Gross Profit ($M)", align: "right", render: (r) => formatMillions(r.gross_profit, "USD") },
              { key: "ebit", label: "EBIT ($M)", align: "right", render: (r) => formatMillions(r.ebit ?? r.operating_income, "USD") },
              { key: "net_income", label: "Net Income ($M)", align: "right", render: (r) => formatMillions(r.net_income, "USD") },
            ]}
          />
        </div>
      )}

      {subTab === "overview_peers" && (
        <div className="space-y-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            Cross-Industry Benchmark Comparison (NKE, ADS, MSFT, HUL)
          </h3>
          <DataTable
            rows={cross}
            searchable
            columns={
              cross.length > 0
                ? Object.keys(cross[0]).map((k) => ({
                    key: k,
                    label: humanizeMetricKey(k),
                    align: typeof cross[0][k] === "number" && k !== "fiscal_year" ? ("right" as const) : ("left" as const),
                    render: (r: Row) =>
                      typeof r[k] === "number" && k !== "fiscal_year"
                        ? formatMetricByKey(k, r[k], ccy)
                        : String(r[k] ?? "N/A"),
                  }))
                : []
            }
          />
        </div>
      )}
    </div>
  );
}

export function MacroView({ bundle }: { bundle: CompanyBundle }) {
  const snap = bundle.phase10.company_snapshot;
  const drivers = bundle.phase10.macro_driver_map?.drivers || [];
  const ccy = snap?.reporting_currency || "USD";
  const [shockBps, setShockBps] = useState<number>(100);
  const [shockResult, setShockResult] = useState<Record<string, unknown> | null>(null);
  const [loading, setLoading] = useState(false);

  const handleShock = async (bps: number) => {
    try {
      setLoading(true);
      setShockBps(bps);
      const res = await runMacroShock(bundle.ticker, ccy === "INR" ? "INDIRLTLT01STM" : "DGS10", bps);
      setShockResult(res);
    } catch {
      setShockResult(null);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Contextual Currency & Benchmark Note */}
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4 text-xs text-[var(--text-secondary)]">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
            Macro-to-Company Transmission Architecture
          </span>
          <div className="flex items-center gap-1.5">
            <EpistemicBadge label="FACT" />
            <span className="text-[var(--text-muted)]">FRED Observations</span>
            <EpistemicBadge label="ANALYST JUDGMENT" />
            <span className="text-[var(--text-muted)]">Operating Exposure</span>
          </div>
        </div>
        <p className="mt-2 leading-relaxed">
          Observed macroeconomic indicators are ingested from FRED (<strong className="text-[var(--text-primary)]">FACT</strong>).
          Company operating sensitivities and margin/demand transmission pathways represent structured{" "}
          <strong className="text-[var(--text-primary)]">ANALYST JUDGMENT</strong>.{" "}
          {ccy !== "USD"
            ? `For ${snap?.company_name} (${ccy}), local yield benchmarks (e.g., INDIRLTLT01STM for INR) are paired with US macro indicators as global demand and FX proxies.`
            : `US Treasury yields, CPI, and global FX/demand indicators feed WACC and revenue/margin assumptions.`}
        </p>
      </div>

      {/* Interactive Macro Shock Simulator */}
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
              Discount-Rate Macro Shock Simulator (Gordon Duration Approximation)
            </h3>
            <p className="mt-0.5 text-[11px] text-[var(--text-muted)]">
              Tests yield-curve shock transmission into WACC / Cost of Equity without altering frozen Phase 1–6 outputs.
            </p>
          </div>
          <div className="flex items-center gap-2">
            {[-100, -50, 50, 100, 200].map((bps) => (
              <button
                key={bps}
                onClick={() => handleShock(bps)}
                disabled={loading}
                className={`rounded border px-2.5 py-1 text-xs font-mono ${
                  shockBps === bps && shockResult
                    ? "border-blue-500/50 bg-blue-600/20 text-blue-300"
                    : "border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[var(--text-secondary)] hover:text-[var(--text-primary)]"
                }`}
              >
                {bps > 0 ? `+${bps}` : bps} bps
              </button>
            ))}
          </div>
        </div>

        {shockResult && (
          <div className="mt-3 grid grid-cols-2 gap-3 border-t border-[var(--border-subtle)] pt-3 text-xs md:grid-cols-4">
            <div>
              <span className="text-[var(--text-muted)]">Base Rate:</span>{" "}
              <strong className="tabular-nums">{formatPct(shockResult.base_discount_rate)}</strong>
            </div>
            <div>
              <span className="text-[var(--text-muted)]">Shocked Rate:</span>{" "}
              <strong className="tabular-nums">{formatPct(shockResult.shocked_discount_rate)}</strong>
            </div>
            <div>
              <span className="text-[var(--text-muted)]">Shocked Value:</span>{" "}
              <strong className="tabular-nums">{formatCurrency(shockResult.shocked_value, ccy)}</strong>
            </div>
            <div>
              <span className="text-[var(--text-muted)]">Implied Delta:</span>{" "}
              <strong className="tabular-nums">{formatPct(shockResult.delta_pct, 2, true)}</strong>
            </div>
          </div>
        )}
      </div>

      <DataTable
        rows={drivers as unknown as Row[]}
        columns={[
          { key: "macro_code", label: "FRED" },
          { key: "macro_variable", label: "Driver" },
          {
            key: "latest_value",
            label: "Observed Value",
            align: "right",
            render: (r) => `${formatNum(r.latest_value, 2)} ${r.unit || ""}`.trim(),
          },
          { key: "observation_date", label: "Obs Date" },
          { key: "observation_epistemic_label", label: "Obs Class", render: (r) => <EpistemicBadge label={String(r.observation_epistemic_label)} /> },
          { key: "exposure_epistemic_label", label: "Exp Class", render: (r) => <EpistemicBadge label={String(r.exposure_epistemic_label)} /> },
          { key: "operating_driver", label: "Operating Driver" },
          { key: "transmission_mechanism", label: "Transmission Mechanism" },
        ]}
      />
    </div>
  );
}
