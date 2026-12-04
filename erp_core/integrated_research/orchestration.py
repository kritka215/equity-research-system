"""Stage 10A — Company-agnostic research orchestration, snapshot, and data-quality gate."""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd
import yaml

from erp_core.integrated_research.common import (
    load_integrated_config,
    normalize_ticker_key,
    ticker_slug,
    utc_timestamp,
)


@dataclass
class ResearchContext:
    """Unified Phase 10 research context assembled from frozen Phases 1-9 outputs."""

    ticker: str
    slug: str
    company_name: str
    exchange: str
    currency: str
    accounting_standard: str
    archetype: str
    valuation_method: str
    valuation_date: str
    fy_end_month: int | None
    company_config: dict[str, Any]
    processed_dir: Path | None
    snapshot: dict[str, Any]
    data_quality_gate: dict[str, dict[str, Any]]
    history_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    performance_summary_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    valuation_summary_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    scenario_valuation_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    sensitivity_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    comps_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    forecast_income_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    forensic_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    nlp_summary_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    nlp_guidance_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    nlp_risk_changes_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    nlp_claims_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    nlp_sentiment_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    backtest_efficiency_df: pd.DataFrame = field(default_factory=pd.DataFrame)
    price_df: pd.DataFrame = field(default_factory=pd.DataFrame)


def _infer_archetype(sector: str, business_model: str | None) -> str:
    if business_model:
        bm = business_model.lower()
        if "bank" in bm:
            return "banking"
        if "tech" in bm or "software" in bm:
            return "technology_software"
        if "staples" in bm or "fmcg" in bm:
            return "consumer_staples_fmcg"
        if "retail" in bm or "consumer" in bm or "apparel" in bm:
            return "consumer_retail"
    sec = (sector or "").lower()
    if "bank" in sec or "financial" in sec:
        return "banking"
    if "tech" in sec or "semiconductor" in sec or "software" in sec:
        return "technology_software"
    if "staples" in sec:
        return "consumer_staples_fmcg"
    if "discretionary" in sec or "retail" in sec:
        return "consumer_retail"
    return "industrials_general"


def _resolve_company_meta(ticker: str, cfg: dict[str, Any]) -> tuple[dict[str, Any], dict[str, Any], Path | None]:
    t_key = normalize_ticker_key(ticker)
    aliases = cfg.get("company_aliases", {})
    alias_entry = aliases.get(t_key) or aliases.get(ticker_slug(t_key)) or {}

    comp_cfg: dict[str, Any] = {}
    if alias_entry.get("config_path") and Path(alias_entry["config_path"]).exists():
        comp_cfg = yaml.safe_load(Path(alias_entry["config_path"]).read_text(encoding="utf-8")) or {}
    else:
        # Check config/<SLUG>.yaml
        cand = Path("config") / f"{ticker_slug(t_key)}.yaml"
        if cand.exists():
            comp_cfg = yaml.safe_load(cand.read_text(encoding="utf-8")) or {}

    # Also check forensic_universe.yaml
    uni_row: dict[str, Any] = {}
    uni_path = Path("config/forensic_universe.yaml")
    if uni_path.exists():
        raw_u = yaml.safe_load(uni_path.read_text(encoding="utf-8")) or {}
        comps = raw_u.get("companies", raw_u) if isinstance(raw_u, dict) else raw_u
        for c in comps:
            if normalize_ticker_key(c.get("ticker", "")) in {t_key, ticker_slug(t_key)}:
                uni_row = c
                break

    if not alias_entry and not comp_cfg and not uni_row:
        raise ValueError(f"Unknown ticker '{ticker}': not found in integrated_research.yaml, config/, or forensic_universe.yaml.")

    proc_dir = Path(alias_entry["processed_dir"]) if alias_entry.get("processed_dir") else None
    if proc_dir is None:
        cand_dir = Path("data/processed") / ticker_slug(t_key).lower()
        if cand_dir.exists():
            proc_dir = cand_dir

    merged_meta = {
        "ticker": comp_cfg.get("ticker") or uni_row.get("ticker") or t_key,
        "slug": comp_cfg.get("slug") or ticker_slug(t_key).lower(),
        "company_name": alias_entry.get("company_name") or comp_cfg.get("company_name") or uni_row.get("name") or t_key,
        "exchange": alias_entry.get("exchange") or comp_cfg.get("exchange") or "US",
        "currency": comp_cfg.get("currency") or "USD",
        "accounting": comp_cfg.get("accounting") or "us_gaap",
        "fy_end_month": comp_cfg.get("fy_end_month"),
        "valuation_date": str(comp_cfg.get("valuation_date") or comp_cfg.get("as_of") or "2026-11-20"),
        "archetype": alias_entry.get("archetype")
        or _infer_archetype(uni_row.get("sector", ""), comp_cfg.get("business_model")),
        "sector": uni_row.get("sector") or comp_cfg.get("business_model") or "General",
    }
    return merged_meta, comp_cfg, proc_dir


def _read_csv_if_exists(path: Path | None) -> pd.DataFrame:
    if path is not None and path.exists():
        return pd.read_csv(path)
    return pd.DataFrame()


def _load_latest_price(ticker: str) -> tuple[float | None, str | None, str | None]:
    prices_dir = Path("data/raw/prices")
    if not prices_dir.exists():
        return None, None, None
    cands = sorted(prices_dir.glob(f"{normalize_ticker_key(ticker)}_*.csv"))
    if not cands:
        cands = sorted(prices_dir.glob(f"{ticker_slug(ticker)}_*.csv"))
    if not cands:
        return None, None, None
    f = cands[-1]
    df = pd.read_csv(f)
    if df.empty or "Date" not in df.columns:
        return None, None, None
    col = "Close" if "Close" in df.columns else "Adj Close"
    last = df.dropna(subset=[col]).iloc[-1]
    return float(last[col]), str(last["Date"]), f.name


def build_research_context(
    ticker: str,
    config_path: str | Path = "config/integrated_research.yaml",
) -> ResearchContext:
    """Assemble unified Phase 10 ResearchContext from frozen Phases 1-9 outputs."""
    cfg = load_integrated_config(config_path)
    meta, comp_cfg, proc_dir = _resolve_company_meta(ticker, cfg)
    archetype = meta["archetype"]
    val_method = "residual_income_banking" if archetype == "banking" else "dcf_fcff_and_comps"

    # Load Phase 1-6 company-specific outputs
    hist_df = pd.DataFrame()
    perf_df = pd.DataFrame()
    val_df = pd.DataFrame()
    scen_val_df = pd.DataFrame()
    sens_df = pd.DataFrame()
    comps_df = pd.DataFrame()
    fcast_df = pd.DataFrame()

    if proc_dir is not None and proc_dir.exists():
        hist_df = _read_csv_if_exists(proc_dir / "canonical_annual_history.csv")
        if hist_df.empty and archetype == "banking":
            hist_df = _read_csv_if_exists(proc_dir / "jpm_banking_history.csv")
        perf_df = _read_csv_if_exists(proc_dir / "performance_summary.csv")
        if perf_df.empty and archetype == "banking":
            perf_df = _read_csv_if_exists(proc_dir / "banking_performance.csv")

        # Valuation location differs between NKE (flat) and Phase 5/6 (valuation/ subdir)
        if archetype == "banking":
            val_df = _read_csv_if_exists(proc_dir / "valuation" / "residual_income_summary.csv")
            sens_df = _read_csv_if_exists(proc_dir / "valuation" / "residual_income_sensitivity.csv")
        else:
            val_df = _read_csv_if_exists(proc_dir / "dcf_valuation_summary.csv")
            if val_df.empty:
                val_df = _read_csv_if_exists(proc_dir / "valuation" / "dcf_summary.csv")
            scen_val_df = _read_csv_if_exists(proc_dir / "dcf_scenario_valuation.csv")
            sens_df = _read_csv_if_exists(proc_dir / "dcf_sensitivity_per_share.csv")
            if sens_df.empty:
                sens_df = _read_csv_if_exists(proc_dir / "valuation" / "dcf_sensitivity.csv")
            comps_df = _read_csv_if_exists(proc_dir / "comps_implied_value_per_share.csv")

        fcast_df = _read_csv_if_exists(proc_dir / "forecast_base_income.csv")
        if fcast_df.empty:
            fcast_df = _read_csv_if_exists(proc_dir / "forecasting" / "forecast_base_income.csv")

    # Fallback to Phase 7 canonical panel if no Phase 1-6 history folder exists
    slug_upper = ticker_slug(meta["ticker"])
    forensic_path = Path("data/processed/forensics/universe/forensic_panel.csv")
    forensic_df = pd.DataFrame()
    if forensic_path.exists():
        f_all = pd.read_csv(forensic_path)
        forensic_df = f_all[f_all["ticker"] == slug_upper].sort_values("fiscal_year").reset_index(drop=True)
    if hist_df.empty:
        rcp_path = Path("data/processed/forensics/universe/raw_canonical_panel.csv")
        if rcp_path.exists():
            r_all = pd.read_csv(rcp_path)
            hist_df = r_all[r_all["ticker"] == slug_upper].sort_values("fiscal_year").reset_index(drop=True)

    # Phase 8 NLP outputs
    ti_dir = Path("data/processed/text_intelligence")
    nlp_sum = _read_csv_if_exists(ti_dir / "text_intelligence_summary.csv")
    nlp_sum = nlp_sum[nlp_sum["ticker"] == slug_upper] if not nlp_sum.empty else nlp_sum
    nlp_guid = _read_csv_if_exists(ti_dir / "guidance_timeline.csv")
    nlp_guid = nlp_guid[nlp_guid["ticker"] == slug_upper] if not nlp_guid.empty else nlp_guid
    nlp_rchg = _read_csv_if_exists(ti_dir / "risk_factor_changes.csv")
    nlp_rchg = nlp_rchg[nlp_rchg["ticker"] == slug_upper] if not nlp_rchg.empty else nlp_rchg
    nlp_clm = _read_csv_if_exists(ti_dir / "claim_outcome_validation.csv")
    nlp_clm = nlp_clm[nlp_clm["ticker"] == slug_upper] if not nlp_clm.empty else nlp_clm
    nlp_sent = _read_csv_if_exists(ti_dir / "sentiment_company_timeline.csv")
    nlp_sent = nlp_sent[nlp_sent["ticker"] == slug_upper] if not nlp_sent.empty else nlp_sent

    # Phase 9 market efficiency outputs
    eff_path = Path("data/processed/backtesting/efficiency_tests.csv")
    eff_df = _read_csv_if_exists(eff_path)
    eff_df = eff_df[eff_df["ticker"] == slug_upper] if not eff_df.empty else eff_df

    mkt_px, mkt_px_date, mkt_px_src = _load_latest_price(meta["ticker"])

    # Data-Quality Gate
    gate = {
        "historical_financials": {
            "status": "available_validated" if not hist_df.empty else "missing",
            "rows": int(len(hist_df)),
            "note": "Sourced from Phase 1-6 canonical history or Phase 7 canonical panel.",
        },
        "financial_forecasts": {
            "status": "available_validated" if not fcast_df.empty else "missing",
            "rows": int(len(fcast_df)),
            "note": "Phase 2/5/6 base forecast income statement." if not fcast_df.empty else "No standalone forecast CSV found.",
        },
        "valuation_outputs": {
            "status": (
                "available_with_caveats"
                if (not val_df.empty and meta["slug"] in {"ads", "hindunilvr"})
                else ("available_validated" if not val_df.empty else "missing")
            ),
            "valuation_method": val_method,
            "rows": int(len(val_df)),
            "note": (
                "Provisional DCF pending full lease-note disclosures."
                if meta["slug"] in {"ads", "hindunilvr"}
                else f"Using {val_method}."
            ),
        },
        "forensic_accounting": {
            "status": (
                "not_applicable"
                if archetype == "banking"
                else ("available_validated" if not forensic_df.empty else "missing")
            ),
            "rows": int(len(forensic_df)),
            "note": "Banks excluded from industrial Beneish/Altman/Sloan panel." if archetype == "banking" else "Phase 7 forensic panel.",
        },
        "nlp_filing_intelligence": {
            "status": "available_with_caveats" if not nlp_sum.empty else "missing",
            "rows": int(len(nlp_sent)),
            "note": "FinBERT unavailable_dependency; 100-row human validation pending_human_annotation." if not nlp_sum.empty else "Ticker not in Phase 8 12-company subset.",
        },
        "market_efficiency_backtest": {
            "status": "available_with_caveats" if not eff_df.empty else "missing",
            "rows": int(len(eff_df)),
            "note": "Conditional on 2026 surviving 37-company universe." if not eff_df.empty else "Ticker not in Phase 9 37-company panel.",
        },
    }

    snapshot = {
        "ticker": meta["ticker"],
        "slug": meta["slug"],
        "company_name": meta["company_name"],
        "exchange": meta["exchange"],
        "reporting_currency": meta["currency"],
        "accounting_standard": meta["accounting"],
        "archetype": archetype,
        "sector": meta["sector"],
        "valuation_method": val_method,
        "valuation_date": meta["valuation_date"],
        "market_price": mkt_px,
        "market_price_date": mkt_px_date,
        "market_price_source": mkt_px_src,
        "peers": comp_cfg.get("peers", []),
        "generated_at_utc": utc_timestamp(),
        "data_quality_summary": {k: v["status"] for k, v in gate.items()},
    }

    return ResearchContext(
        ticker=meta["ticker"],
        slug=meta["slug"],
        company_name=meta["company_name"],
        exchange=meta["exchange"],
        currency=meta["currency"],
        accounting_standard=meta["accounting"],
        archetype=archetype,
        valuation_method=val_method,
        valuation_date=meta["valuation_date"],
        fy_end_month=meta["fy_end_month"],
        company_config=comp_cfg,
        processed_dir=proc_dir,
        snapshot=snapshot,
        data_quality_gate=gate,
        history_df=hist_df,
        performance_summary_df=perf_df,
        valuation_summary_df=val_df,
        scenario_valuation_df=scen_val_df,
        sensitivity_df=sens_df,
        comps_df=comps_df,
        forecast_income_df=fcast_df,
        forensic_df=forensic_df,
        nlp_summary_df=nlp_sum,
        nlp_guidance_df=nlp_guid,
        nlp_risk_changes_df=nlp_rchg,
        nlp_claims_df=nlp_clm,
        nlp_sentiment_df=nlp_sent,
        backtest_efficiency_df=eff_df,
    )
