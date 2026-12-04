export interface CompanyListItem {
  ticker: string;
  slug: string;
  company_name: string;
  exchange: string;
  archetype: string;
  currency: string;
  market_price: number | null;
  valuation_method: string | null;
  has_integrated_report: boolean;
  conclusion: string | null;
  validation_status: string | null;
  generated_at_utc: string | null;
  is_primary_case: boolean;
}

export interface DataQualityModule {
  status: string;
  rows: number;
  note: string;
  valuation_method?: string;
}

export interface CompanySnapshot {
  ticker: string;
  slug: string;
  company_name: string;
  exchange: string;
  reporting_currency: string;
  accounting_standard: string;
  archetype: string;
  sector: string;
  valuation_method: string;
  valuation_date: string;
  market_price: number | null;
  market_price_date: string | null;
  market_price_source: string | null;
  peers: string[];
  generated_at_utc: string;
  data_quality_summary: Record<string, string>;
}

export interface MacroDriver {
  macro_code: string;
  macro_variable: string;
  latest_value: number | null;
  unit: string;
  observation_date: string | null;
  source_file: string | null;
  observation_epistemic_label: string;
  transmission_mechanism: string;
  industry_impact: string;
  company_exposure: string;
  exposure_epistemic_label: string;
  operating_driver: string;
  forecast_input: string;
  valuation_impact: string;
  direction_rationale: string;
}

export interface AssumptionRow {
  assumption_id: string;
  ticker: string;
  currency: string;
  assumption_name: string;
  assumption_category: string;
  model_variable: string;
  base_case_value: number | null;
  bull_case_value: number | null;
  bear_case_value: number | null;
  unit: string;
  effective_period: string;
  source_type: string;
  source_reference: string;
  source_date: string;
  macro_driver: string;
  transmission_mechanism: string;
  rationale: string;
  confidence_level: string;
  validation_status: string;
  valuation_impact: string;
}

export interface EvidenceRow {
  evidence_id: string;
  ticker: string;
  source_type: string;
  source_name: string;
  source_reference: string;
  publication_date: string;
  period_covered: string;
  evidence_category: string;
  evidence_text: string;
  normalised_claim: string;
  related_thesis_proposition: string;
  evidence_direction: string;
  materiality: string;
  reliability: string;
  validation_status: string;
  evaluation_rationale: string;
}

export interface ThesisProposition {
  proposition_id: string;
  category: string;
  claim: string;
  supporting_evidence: string[];
  contradicting_evidence: string[];
  neutral_evidence: string[];
  related_assumptions: string[];
  valuation_impact: string;
  confidence_level: string;
  status: string;
  last_updated: string;
}

export interface CompanyBundle {
  ticker: string;
  slug: string;
  phase10: {
    company_snapshot: CompanySnapshot | null;
    macro_driver_map: {
      ticker: string;
      archetype: string;
      currency: string;
      driver_count: number;
      drivers: MacroDriver[];
    } | null;
    assumption_register: AssumptionRow[];
    assumption_lineage: {
      node_count: number;
      edge_count: number;
      edges: { from: string; to: string; relation: string }[];
    } | null;
    scenario_analysis: {
      ticker: string;
      currency: string;
      valuation_method: string;
      market_price: number | null;
      scenarios: Record<
        string,
        {
          label: string;
          implied_value_per_share: number | null;
          source: string;
          epistemic_label: string;
        }
      >;
    } | null;
    valuation_bridge: {
      base_implied_value: number | null;
      bull_implied_value: number | null;
      bear_implied_value: number | null;
      market_price: number | null;
      base_vs_market_upside_pct: number | null;
      comps_reconciliation: Record<string, unknown>[];
      reconciliation_note: string;
      bridge_chain: Record<string, unknown>[];
    } | null;
    thesis_propositions: ThesisProposition[] | null;
    investment_thesis: {
      conclusion: string;
      conclusion_rationale: string;
      supporting_evidence_count: number;
      contradicting_evidence_count: number;
      generated_at_utc: string;
      confidence_methodology: string;
    } | null;
    evidence_registry: EvidenceRow[];
    evidence_monitor: {
      total_evidence_items: number;
      supporting_count: number;
      contradicting_count: number;
      neutral_count: number;
      uncertain_requires_review_count: number;
      thesis_version: number;
      thesis_delta: string;
      continuous_internet_monitoring: boolean;
    } | null;
    thesis_history: Record<string, unknown>[] | null;
    research_report: {
      metadata: {
        report_version: string;
        ticker: string;
        company_name: string;
        currency: string;
        valuation_date: string;
        generated_at_utc: string;
        data_quality_gate: Record<string, DataQualityModule>;
      };
      sections: Record<string, unknown>;
    } | null;
    validation_report: {
      status: string;
      checks: Record<string, unknown>;
    } | null;
    execution_manifest: Record<string, unknown> | null;
    has_pdf: boolean;
  };
  financials: Record<string, Record<string, unknown>[]>;
  forecasts: Record<string, Record<string, unknown>[]>;
  valuation_details: Record<string, Record<string, unknown>[]>;
  industry: Record<string, Record<string, unknown>[]>;
  forensics: Record<string, unknown>[];
  nlp: Record<string, Record<string, unknown>[]>;
  quant: {
    efficiency_tests_ticker: Record<string, unknown>[];
    signal_validation: Record<string, unknown>[];
    strategy_comparison: Record<string, unknown>[];
    robustness_results: Record<string, unknown>[];
    research_summary: Record<string, unknown> | null;
  };
}
