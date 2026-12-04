"use client";

import React, { useMemo } from "react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import type { CompanyBundle } from "@/lib/types";
import { currencyMillionsHeader, formatMillions, formatPct, humanizeMetricKey, sanitizeLabel } from "@/lib/format";
import { EpistemicBadge } from "@/components/Badges";
import { DataTable } from "@/components/DataTable";

type Row = Record<string, unknown>;

export function CompanyProfileView({ bundle }: { bundle: CompanyBundle }) {
  const snap = bundle.phase10.company_snapshot;
  const ccy = snap?.reporting_currency || "USD";
  const isBank = snap?.archetype === "banking";
  const ind = bundle.industry || {};
  const thesis = bundle.phase10.investment_thesis;
  const props = bundle.phase10.thesis_propositions || [];

  const segRows = useMemo(
    () => (ind.nke_segment_economics || ind.ads_segment_disclosures || []) as Row[],
    [ind],
  );
  const supplyRows = useMemo(() => (ind.supply_chain_exposure || []) as Row[], [ind]);
  const tariffRows = useMemo(() => (ind.tariff_sensitivity_scenarios || []) as Row[], [ind]);
  const limitations = useMemo(
    () => ((ind.msft_segment_limitations || ind.hul_disclosure_limitations || []) as Row[]),
    [ind],
  );

  // Latest geographic & product segment breakdown
  const { geoChart, prodChart, latestSegFy } = useMemo(() => {
    if (!segRows.length) return { geoChart: [], prodChart: [], latestSegFy: null };
    const maxFy = Math.max(...segRows.map((r) => Number(r.fiscal_year ?? 0)));
    const latest = segRows.filter((r) => Number(r.fiscal_year ?? 0) === maxFy);
    const revKey = latest.some((r) => r.revenue_usd_m !== undefined) ? "revenue_usd_m" : "revenue_local_m";
    const geo = latest
      .filter((r) => String(r.dimension || "").toLowerCase().includes("geo"))
      .map((r) => ({
        name: String(r.segment_name || ""),
        revenue: Number(r[revKey] ?? 0),
        ebit: Number(r.segment_ebit_usd_m ?? 0),
      }));
    const prod = latest
      .filter((r) => !String(r.dimension || "").toLowerCase().includes("geo"))
      .map((r) => ({
        name: String(r.segment_name || ""),
        revenue: Number(r[revKey] ?? 0),
      }));
    return { geoChart: geo, prodChart: prod, latestSegFy: maxFy };
  }, [segRows]);

  const strengths = props.filter((p) => p.supporting_evidence.length >= p.contradicting_evidence.length).slice(0, 3);

  return (
    <div className="space-y-5">
      {/* Business Model & Overview */}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4 lg:col-span-2">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-bold text-[var(--text-primary)]">
              Business Model & Corporate Profile — {snap?.company_name}
            </h2>
            <EpistemicBadge label="FACT" />
          </div>
          <p className="text-xs leading-relaxed text-[var(--text-secondary)]">
            <strong>{snap?.company_name}</strong> ({snap?.exchange}: {snap?.ticker}) operates within the{" "}
            <strong>{sanitizeLabel(snap?.archetype || snap?.sector)}</strong> archetype and reports under{" "}
            <strong>{sanitizeLabel(snap?.accounting_standard)}</strong> in <strong>{ccy}</strong>.{" "}
            {thesis?.conclusion_rationale || ""}
          </p>
          <div className="mt-4 grid grid-cols-2 gap-3 border-t border-[var(--border-subtle)] pt-3 text-xs md:grid-cols-4">
            <div>
              <div className="text-[10px] font-semibold uppercase text-[var(--text-muted)]">Exchange</div>
              <div className="mt-0.5 font-mono font-semibold text-[var(--text-primary)]">{snap?.exchange || "N/A"}</div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-[var(--text-muted)]">Reporting Basis</div>
              <div className="mt-0.5 font-semibold text-[var(--text-primary)]">
                {sanitizeLabel(snap?.accounting_standard)}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-[var(--text-muted)]">Business Archetype</div>
              <div className="mt-0.5 font-semibold text-[var(--text-primary)]">
                {sanitizeLabel(snap?.archetype || snap?.sector)}
              </div>
            </div>
            <div>
              <div className="text-[10px] font-semibold uppercase text-[var(--text-muted)]">Primary Peer Set</div>
              <div className="mt-0.5 font-mono text-[var(--text-primary)]">{snap?.peers?.join(", ") || "N/A"}</div>
            </div>
          </div>
        </div>

        <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
          <div className="mb-2 flex items-center justify-between">
            <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
              Competitive Advantages & Dependencies
            </h3>
            <EpistemicBadge label="ANALYST JUDGMENT" />
          </div>
          {strengths.length > 0 ? (
            <ul className="space-y-2 text-xs text-[var(--text-secondary)]">
              {strengths.map((s) => (
                <li key={s.proposition_id} className="leading-relaxed">
                  <strong className="text-[var(--text-primary)]">{sanitizeLabel(s.category)}:</strong> {s.claim}
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-[var(--text-muted)]">See Investment Thesis for competitive moat evidence.</p>
          )}
        </div>
      </div>

      {/* Segment & Geographic Breakdown */}
      {(geoChart.length > 0 || prodChart.length > 0) ? (
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
          {geoChart.length > 0 && (
            <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                  Geographic Revenue Mix (FY{latestSegFy} {currencyMillionsHeader(ccy)})
                </h3>
                <EpistemicBadge label="FACT" />
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={geoChart} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" stroke="#475569" fontSize={11} />
                    <YAxis dataKey="name" type="category" width={110} stroke="#475569" fontSize={11} />
                    <Tooltip formatter={(v: unknown) => formatMillions(v, ccy)} />
                    <Bar dataKey="revenue" name="Revenue" fill="#1d4ed8" radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}

          {prodChart.length > 0 && (
            <div className="rounded-md border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4">
              <div className="mb-2 flex items-center justify-between">
                <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
                  Product / Category Revenue Mix (FY{latestSegFy} {currencyMillionsHeader(ccy)})
                </h3>
                <EpistemicBadge label="FACT" />
              </div>
              <div className="h-56 w-full">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={prodChart} layout="vertical">
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis type="number" stroke="#475569" fontSize={11} />
                    <YAxis dataKey="name" type="category" width={110} stroke="#475569" fontSize={11} />
                    <Tooltip formatter={(v: unknown) => formatMillions(v, ccy)} />
                    <Bar dataKey="revenue" name="Revenue" fill="#0f766e" radius={[0, 3, 3, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </div>
          )}
        </div>
      ) : (
        <div className="rounded-md border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
          <strong>Segment Disclosure Availability:</strong>{" "}
          {isBank
            ? "Banking statements are organized by Net Interest Income, Non-Interest Income, Loans, and Deposits rather than industrial product segments."
            : "Detailed geographic or product segment revenue breakdowns are not disclosed in a standardized table for this ticker in the processed dataset."}
        </div>
      )}

      {limitations.length > 0 && (
        <DataTable
          rows={limitations}
          columns={Object.keys(limitations[0]).map((k) => ({
            key: k,
            label: humanizeMetricKey(k),
          }))}
        />
      )}

      {/* Supply Chain & Tariff Exposure (when disclosed) */}
      {supplyRows.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            Disclosed Supply Chain & Manufacturing Footprint
          </h3>
          <DataTable
            rows={supplyRows}
            columns={Object.keys(supplyRows[0])
              .slice(0, 6)
              .map((k) => ({
                key: k,
                label: humanizeMetricKey(k),
                align: typeof supplyRows[0][k] === "number" && k !== "fiscal_year" ? ("right" as const) : ("left" as const),
                render: (r: Row) =>
                  k === "share_of_units_pct" && typeof r[k] === "number"
                    ? formatPct(Number(r[k]) > 1 ? Number(r[k]) / 100 : r[k], 1)
                    : String(r[k] ?? "N/A"),
              }))}
          />
        </div>
      )}

      {tariffRows.length > 0 && (
        <div className="space-y-3">
          <h3 className="text-xs font-bold uppercase tracking-wider text-[var(--text-secondary)]">
            Tariff & Sourcing Cost Sensitivity Scenarios
          </h3>
          <DataTable
            rows={tariffRows}
            columns={Object.keys(tariffRows[0])
              .slice(0, 7)
              .map((k) => ({
                key: k,
                label: humanizeMetricKey(k),
                align: typeof tariffRows[0][k] === "number" ? ("right" as const) : ("left" as const),
              }))}
          />
        </div>
      )}
    </div>
  );
}
