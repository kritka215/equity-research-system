"use client";

import React, { useState } from "react";
import type { CompanyBundle } from "@/lib/types";
import { formatNum, formatPct } from "@/lib/format";
import { StatusBadge } from "@/components/Badges";
import { DataTable } from "@/components/DataTable";

export function ForensicsView({ bundle }: { bundle: CompanyBundle }) {
  const isBank = bundle.phase10.company_snapshot?.archetype === "banking";
  const rows = bundle.forensics || [];
  const latest = rows.length > 0 ? rows[rows.length - 1] : null;

  if (isBank) {
    return (
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-5 text-xs text-[var(--text-secondary)]">
        <strong className="text-[var(--text-primary)]">Not Applicable for Banking Archetype:</strong> Beneish M-Score, Sloan Accruals, Piotroski F-Score, and Altman Z-Score models are excluded for financial institutions in Phase 7. Use Financials & Valuation (Residual Income) for banking health.
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <div className="rounded border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
        <strong>Screening Diagnostics Only:</strong> Beneish M-Score (&gt; -1.78 flags potential earnings manipulation), Sloan Accrual Ratio (&gt; +10% flags accrual-heavy earnings), Piotroski F-Score (0–9 fundamental strength), and Altman Z-Score (&lt; 1.81 distress zone) are statistical screens—never standalone proof of fraud or distress.
      </div>

      {latest && (
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
          <MetricTile label={`Beneish M-Score (FY${latest.fiscal_year})`} value={formatNum(latest.m_score, 3)} sub={String(latest.beneish_flag ?? "N/A")} />
          <MetricTile label="Sloan Accrual Ratio" value={formatPct(latest.accrual_ratio, 2)} sub={`Cash Conv: ${formatNum(latest.cash_conversion, 2)}x`} />
          <MetricTile label="Piotroski F-Score" value={`${latest.f_score_total ?? "N/A"} / 9`} sub={String(latest.piotroski_dq ?? "N/A")} />
          <MetricTile label={`Altman (${latest.formulation ?? "Z"})`} value={formatNum(latest.z_score, 2)} sub={String(latest.distress_zone ?? "N/A")} />
        </div>
      )}

      <DataTable
        rows={rows}
        emptyMessage="No Phase 7 forensic accounting records available for this ticker."
        columns={[
          { key: "fiscal_year", label: "FY" },
          { key: "filing_date", label: "Filing Date" },
          { key: "m_score", label: "M-Score", align: "right", render: (r) => formatNum(r.m_score, 3) },
          { key: "beneish_flag", label: "Beneish" },
          { key: "accrual_ratio", label: "Sloan Accrual", align: "right", render: (r) => formatPct(r.accrual_ratio, 2) },
          { key: "f_score_total", label: "F-Score", align: "right" },
          { key: "z_score", label: "Altman", align: "right", render: (r) => formatNum(r.z_score, 2) },
          { key: "distress_zone", label: "Zone" },
          { key: "reality_check_flag_count", label: "Flags", align: "right" },
        ]}
      />
    </div>
  );
}

function MetricTile({ label, value, sub }: { label: string; value: string; sub: string }) {
  return (
    <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-3">
      <div className="text-[11px] text-[var(--text-muted)]">{label}</div>
      <div className="mt-1 text-base font-bold tabular-nums">{value}</div>
      <div className="mt-0.5 text-[11px] text-[var(--text-secondary)]">{sub}</div>
    </div>
  );
}

export function FilingsNlpView({ bundle }: { bundle: CompanyBundle }) {
  const [tab, setTab] = useState<"filings" | "sentiment" | "guidance" | "risks" | "claims">("filings");
  const filings = bundle.nlp.filing_metadata || [];
  const sentiment = bundle.nlp.sentiment_company_timeline || [];
  const guidance = bundle.nlp.guidance_timeline || [];
  const risks = bundle.nlp.risk_factor_changes || [];
  const claims = bundle.nlp.claim_outcome_validation || [];

  return (
    <div className="space-y-4">
      <div className="rounded border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
        Phase 8 Validation Limitations: FinBERT remains <strong>unavailable_dependency</strong> (no scores fabricated), and the 100-observation human validation sample remains <strong>pending_human_annotation</strong>. Coverage is limited to 12 US non-financial companies (2023–2026).
      </div>

      <div className="flex flex-wrap gap-1.5">
        {[
          { id: "filings", label: `Filings (${filings.length})` },
          { id: "sentiment", label: `LM Sentiment (${sentiment.length})` },
          { id: "guidance", label: `Guidance (${guidance.length})` },
          { id: "risks", label: `Risk Changes (${risks.length})` },
          { id: "claims", label: `Claim Validation (${claims.length})` },
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setTab(t.id as typeof tab)}
            className={`rounded border px-3 py-1.5 text-xs font-medium ${
              tab === t.id
                ? "border-blue-500/40 bg-blue-600/20 text-blue-300"
                : "border-[var(--border-subtle)] bg-[var(--bg-panel)] text-[var(--text-secondary)]"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {tab === "filings" && (
        <DataTable
          rows={filings}
          emptyMessage="Ticker not included in Phase 8 12-company SEC corpus."
          columns={[
            { key: "form_type", label: "Form" },
            { key: "period_end", label: "Period End" },
            { key: "filing_date", label: "Filing Date" },
            { key: "accession_number", label: "Accession" },
            { key: "sections_extracted", label: "Sections" },
            { key: "total_paragraphs", label: "Paragraphs", align: "right" },
            { key: "parse_status", label: "Status", render: (r) => <StatusBadge status={String(r.parse_status)} /> },
          ]}
        />
      )}

      {tab === "sentiment" && (
        <DataTable
          rows={sentiment}
          emptyMessage="No sentiment timeline rows for this ticker."
          columns={[
            { key: "form_type", label: "Form" },
            { key: "period_end", label: "Period End" },
            { key: "section_code", label: "Section" },
            { key: "total_words", label: "Words", align: "right" },
            { key: "lm_net_tone", label: "LM Net Tone", align: "right", render: (r) => formatNum(r.lm_net_tone, 4) },
            { key: "lm_net_tone_delta", label: "Tone Delta", align: "right", render: (r) => formatNum(r.lm_net_tone_delta, 4) },
            { key: "lm_uncertainty_ratio", label: "Uncertainty", align: "right", render: (r) => formatNum(r.lm_uncertainty_ratio, 4) },
          ]}
        />
      )}

      {tab === "guidance" && (
        <DataTable
          rows={guidance}
          searchable
          emptyMessage="No extracted guidance items for this ticker."
          columns={[
            { key: "form_type", label: "Form" },
            { key: "filing_date", label: "Filing Date" },
            { key: "metric", label: "Metric" },
            { key: "target_horizon", label: "Horizon" },
            { key: "guidance_type", label: "Type" },
            { key: "midpoint_value", label: "Midpoint", align: "right", render: (r) => formatNum(r.midpoint_value, 2) },
            { key: "revision_status", label: "Revision" },
          ]}
        />
      )}

      {tab === "risks" && (
        <DataTable
          rows={risks}
          searchable
          maxRows={80}
          emptyMessage="No YoY risk factor changes for this ticker."
          columns={[
            { key: "current_period_end", label: "Period" },
            { key: "change_type", label: "Change" },
            { key: "risk_category", label: "Category" },
            { key: "similarity_score", label: "Sim", align: "right", render: (r) => formatNum(r.similarity_score, 3) },
            { key: "risk_title", label: "Risk Summary" },
          ]}
        />
      )}

      {tab === "claims" && (
        <DataTable
          rows={claims}
          searchable
          emptyMessage="No MD&A claim validation rows for this ticker."
          columns={[
            { key: "form_type", label: "Form" },
            { key: "period_end", label: "Claim Period" },
            { key: "outcome_period_end", label: "Outcome Period" },
            { key: "claim_type", label: "Claim Type" },
            { key: "validation_status", label: "Status", render: (r) => <StatusBadge status={String(r.validation_status)} /> },
            { key: "comparability_note", label: "Comparability Note" },
          ]}
        />
      )}
    </div>
  );
}

export function QuantResearchView({ bundle }: { bundle: CompanyBundle }) {
  const eff = bundle.quant.efficiency_tests_ticker || [];
  const sig = bundle.quant.signal_validation || [];
  const strat = bundle.quant.strategy_comparison || [];

  return (
    <div className="space-y-5">
      <div className="rounded border border-amber-300 bg-amber-50 px-3.5 py-2.5 text-xs text-amber-900">
        Phase 9 Research Disclosure: Conditional on 2026 surviving 37-company universe (survivorship bias not eliminated); annual 10-K fundamentals (`filing_date + 1 trading day`); 10 bps estimated cost / 100 bps hypothetical borrow. <strong>0 of 16 strategies achieved out_of_sample_supported.</strong>
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
          Ticker Weak-Form Market Efficiency Tests ({eff.length} tests for {bundle.slug})
        </h3>
        <DataTable
          rows={eff}
          searchable
          emptyMessage="Ticker not included in Phase 9 37-company efficiency panel."
          columns={[
            { key: "test", label: "Test" },
            { key: "sample_size", label: "N", align: "right" },
            { key: "estimate", label: "Estimate", align: "right", render: (r) => formatNum(r.estimate, 4) },
            { key: "p_value", label: "Raw p", align: "right", render: (r) => formatNum(r.p_value, 4) },
            { key: "adjusted_p_value", label: "BH q", align: "right", render: (r) => formatNum(r.adjusted_p_value, 4) },
            { key: "interpretation", label: "Interpretation" },
          ]}
        />
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
          Universe Signal Validation (Cross-Sectional Rank IC)
        </h3>
        <DataTable
          rows={sig}
          columns={[
            { key: "signal_name", label: "Signal" },
            { key: "periods_evaluated", label: "Periods", align: "right" },
            { key: "avg_cross_section_n", label: "Avg N", align: "right", render: (r) => formatNum(r.avg_cross_section_n, 1) },
            { key: "mean_rank_ic", label: "Mean IC", align: "right", render: (r) => formatNum(r.mean_rank_ic, 4) },
            { key: "ic_t_stat", label: "t-stat", align: "right", render: (r) => formatNum(r.ic_t_stat, 2) },
            { key: "bh_q_value", label: "BH q", align: "right", render: (r) => formatNum(r.bh_q_value, 4) },
          ]}
        />
      </div>

      <div>
        <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-[var(--text-secondary)]">
          Strategy Backtest Comparison (16 Tercile Strategies · 2018–2026)
        </h3>
        <DataTable
          rows={strat}
          searchable
          columns={[
            { key: "strategy_id", label: "Strategy" },
            { key: "net_cagr", label: "Net CAGR", align: "right", render: (r) => formatPct(r.net_cagr, 2) },
            { key: "net_sharpe", label: "Net Sharpe", align: "right", render: (r) => formatNum(r.net_sharpe, 2) },
            { key: "oos_sharpe", label: "OOS Sharpe", align: "right", render: (r) => formatNum(r.oos_sharpe, 2) },
            { key: "oos_alpha_ann", label: "OOS Alpha", align: "right", render: (r) => formatPct(r.oos_alpha_ann, 2, true) },
            { key: "oos_bh_q_value", label: "OOS BH q", align: "right", render: (r) => formatNum(r.oos_bh_q_value, 4) },
            { key: "classification", label: "Class", render: (r) => <StatusBadge status={String(r.classification)} /> },
          ]}
        />
      </div>
    </div>
  );
}
