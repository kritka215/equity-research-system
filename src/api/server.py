"""Local ThreadingHTTPServer API exposing Phases 1-10 outputs without modifying frozen engines."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import math
import os
from pathlib import Path
from src.api.report_pdf import generate_research_report_pdf_bytes
import threading
import traceback
from typing import Any
from urllib.parse import parse_qs, unquote, urlparse
import uuid

import pandas as pd
import yaml

from erp_core.integrated_research.assumption_register import build_assumption_register
from erp_core.integrated_research.common import load_integrated_config, normalize_ticker_key, ticker_slug
from erp_core.integrated_research.macro_transmission import build_macro_driver_map
from erp_core.integrated_research.orchestration import build_research_context
from erp_core.integrated_research.scenario_valuation import (
    build_scenario_and_valuation_bridge,
    propagate_macro_shock_to_valuation,
)
from src.integrated_research.build_integrated_research import build_integrated_research

_JOBS: dict[str, dict[str, Any]] = {}
_JOBS_LOCK = threading.Lock()
_EXECUTOR = ThreadPoolExecutor(max_workers=2)


def _clean_json(obj: Any) -> Any:
    """Recursively convert NaN/Inf to None for valid RFC-8259 JSON."""
    if isinstance(obj, float):
        return None if (math.isnan(obj) or math.isinf(obj)) else obj
    if isinstance(obj, dict):
        return {str(k): _clean_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_clean_json(v) for v in obj]
    return obj


def _read_json(path: Path) -> Any:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return None


def _read_csv_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists() or path.stat().st_size <= 2:
        return []
    df = pd.read_csv(path)
    return _clean_json(df.to_dict("records"))


def _resolve_company_dirs(ticker: str) -> tuple[str, str, Path | None, Path]:
    cfg = load_integrated_config()
    t_key = normalize_ticker_key(ticker)
    slug = ticker_slug(t_key).upper()
    aliases = cfg.get("company_aliases", {})
    alias = aliases.get(t_key) or aliases.get(slug) or {}
    known_tickers = {normalize_ticker_key(k) for k in aliases}
    uni_path = Path("config/forensic_universe.yaml")
    if uni_path.exists():
        raw = yaml.safe_load(uni_path.read_text(encoding="utf-8")) or {}
        comps = raw.get("companies", raw) if isinstance(raw, dict) else raw
        for c in comps:
            known_tickers.add(str(c.get("ticker", "")).upper())
    if t_key not in known_tickers and slug not in known_tickers:
        raise ValueError(f"Unknown ticker '{ticker}'")
    proc_dir = Path(alias["processed_dir"]) if alias.get("processed_dir") else Path("data/processed") / slug.lower()
    if not proc_dir.exists():
        proc_dir = None
    ir_dir = Path(cfg.get("outputs", {}).get("base_dir", "data/processed/integrated_research")) / slug
    return t_key, slug, proc_dir, ir_dir


def list_companies() -> list[dict[str, Any]]:
    """Return catalog of primary validation companies and 37-company universe tickers."""
    cfg = load_integrated_config()
    aliases = cfg.get("company_aliases", {})
    ir_base = Path(cfg.get("outputs", {}).get("base_dir", "data/processed/integrated_research"))

    seen: set[str] = set()
    rows: list[dict[str, Any]] = []

    # Primary companies first
    for ticker_key in ["NKE", "MSFT", "HINDUNILVR.NS", "JPM", "ADS.DE"]:
        info = aliases.get(ticker_key, {})
        slug = ticker_slug(ticker_key).upper()
        seen.add(slug)
        ir_dir = ir_base / slug
        snap = _read_json(ir_dir / "company_snapshot.json") or {}
        manifest = _read_json(ir_dir / "execution_manifest.json") or {}
        rows.append(
            {
                "ticker": ticker_key,
                "slug": slug,
                "company_name": info.get("company_name") or snap.get("company_name") or ticker_key,
                "exchange": info.get("exchange") or snap.get("exchange") or "US",
                "archetype": info.get("archetype") or snap.get("archetype") or "general",
                "currency": snap.get("reporting_currency") or ("INR" if "HINDUNILVR" in slug else ("EUR" if "ADS" in slug else "USD")),
                "market_price": snap.get("market_price"),
                "valuation_method": snap.get("valuation_method"),
                "has_integrated_report": (ir_dir / "research_report.json").exists(),
                "conclusion": manifest.get("conclusion"),
                "validation_status": manifest.get("validation_status"),
                "generated_at_utc": snap.get("generated_at_utc"),
                "is_primary_case": True,
            }
        )

    # Universe companies from forensic_universe.yaml
    uni_path = Path("config/forensic_universe.yaml")
    if uni_path.exists():
        raw = yaml.safe_load(uni_path.read_text(encoding="utf-8")) or {}
        comps = raw.get("companies", raw) if isinstance(raw, dict) else raw
        for c in comps:
            t = str(c.get("ticker", "")).upper()
            if not t or t in seen:
                continue
            seen.add(t)
            ir_dir = ir_base / t
            snap = _read_json(ir_dir / "company_snapshot.json") or {}
            manifest = _read_json(ir_dir / "execution_manifest.json") or {}
            rows.append(
                {
                    "ticker": t,
                    "slug": t,
                    "company_name": c.get("name", t),
                    "exchange": "US",
                    "archetype": c.get("sector", "General"),
                    "currency": "USD",
                    "market_price": snap.get("market_price"),
                    "valuation_method": snap.get("valuation_method"),
                    "has_integrated_report": (ir_dir / "research_report.json").exists(),
                    "conclusion": manifest.get("conclusion"),
                    "validation_status": manifest.get("validation_status"),
                    "generated_at_utc": snap.get("generated_at_utc"),
                    "is_primary_case": False,
                }
            )
    return _clean_json(rows)


def _reconcile_assumption_register(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Derive valuation_incorporated and affected_model_fields programmatically from assumption metadata."""
    out: list[dict[str, Any]] = []
    direct_vars = {
        "base_revenue": ["forecast.revenue_base", "dcf.fcff"],
        "revenue_growth": ["forecast.revenue", "dcf.fcff"],
        "ebit_margin": ["forecast.ebit", "dcf.fcff"],
        "wacc": ["dcf.discount_rate", "dcf.terminal_value", "dcf.equity_value_per_share"],
        "discount_rate": ["dcf.discount_rate", "dcf.terminal_value", "dcf.equity_value_per_share"],
        "cost_of_equity": ["ri.discount_rate", "ri.pv_residual_income", "ri.equity_value_per_share"],
        "terminal_growth": ["dcf.terminal_value", "dcf.equity_value_per_share"],
        "roe": ["ri.residual_income", "ri.equity_value_per_share"],
    }
    for row in rows:
        rec = dict(row)
        mv = str(rec.get("model_variable") or "").strip().lower()
        cat = str(rec.get("assumption_category") or "").strip().lower()
        impact = str(rec.get("valuation_impact") or "").strip().lower()

        if mv in direct_vars:
            rec["valuation_incorporated"] = True
            rec["affected_model_fields"] = direct_vars[mv]
        elif "macro" in cat:
            # Macro exposures are contextual/transmission drivers unless explicitly mapped to WACC/Ke
            rec["valuation_incorporated"] = False
            rec["affected_model_fields"] = ["macro_transmission_context"]
        elif any(tok in impact for tok in ("dcf", "residual income", "fcff", "equity value", "forecast")):
            rec["valuation_incorporated"] = True
            rec["affected_model_fields"] = ["valuation.model_input"]
        else:
            rec["valuation_incorporated"] = False
            rec["affected_model_fields"] = []
        out.append(rec)
    return out


def load_company_bundle(ticker: str) -> dict[str, Any]:
    """Load complete real Phases 1-10 JSON/CSV data bundle for a ticker."""
    t_key, slug, proc_dir, ir_dir = _resolve_company_dirs(ticker)

    # Integrated Phase 10 bundle
    p10 = {
        "company_snapshot": _read_json(ir_dir / "company_snapshot.json"),
        "macro_driver_map": _read_json(ir_dir / "macro_driver_map.json"),
        "assumption_register": _reconcile_assumption_register(
            _read_csv_records(ir_dir / "assumption_register.csv")
        ),
        "assumption_lineage": _read_json(ir_dir / "assumption_lineage.json"),
        "scenario_analysis": _read_json(ir_dir / "scenario_analysis.json"),
        "valuation_bridge": _read_json(ir_dir / "valuation_bridge.json"),
        "thesis_propositions": _read_json(ir_dir / "thesis_propositions.json"),
        "investment_thesis": _read_json(ir_dir / "investment_thesis.json"),
        "evidence_registry": _read_csv_records(ir_dir / "evidence_registry.csv"),
        "evidence_monitor": _read_json(ir_dir / "evidence_monitor.json"),
        "thesis_history": _read_json(ir_dir / "thesis_history.json"),
        "research_report": _read_json(ir_dir / "research_report.json"),
        "validation_report": _read_json(ir_dir / "validation_report.json"),
        "execution_manifest": _read_json(ir_dir / "execution_manifest.json"),
        "has_pdf": (ir_dir / "research_report.pdf").exists(),
    }

    # Financials & Forecasts & Valuation & Industry from Phases 1-6
    financials: dict[str, Any] = {}
    forecasts: dict[str, Any] = {}
    valuation_details: dict[str, Any] = {}
    industry: dict[str, Any] = {}

    if proc_dir is not None and proc_dir.exists():
        for name in [
            "canonical_annual_history.csv",
            "jpm_banking_history.csv",
            "banking_performance.csv",
            "performance_summary.csv",
            "performance_ratios.csv",
            "performance_growth.csv",
            "performance_dupont.csv",
            "performance_cash_flow_quality.csv",
            "performance_working_capital.csv",
        ]:
            recs = _read_csv_records(proc_dir / name)
            if recs:
                financials[name.replace(".csv", "")] = recs

        # Forecasts: search both flat proc_dir (NKE) and forecasting/ subdir (MSFT/HUL/ADS)
        f_dirs = [proc_dir, proc_dir / "forecasting"]
        forecast_specs = [
            ("forecast_base_income", ["forecast_base_income.csv", "forecast_income_statement.csv"], "income"),
            ("forecast_base_balance", ["forecast_base_balance.csv", "forecast_balance_sheet.csv"], "balance"),
            ("forecast_base_cashflow", ["forecast_base_cashflow.csv", "forecast_cash_flow.csv"], "cashflow"),
            ("forecast_base_fcff", ["forecast_base_fcff.csv"], None),
            ("forecast_bull_income", ["forecast_bull_income.csv"], None),
            ("forecast_bear_income", ["forecast_bear_income.csv"], None),
            ("forecast_bull_balance", ["forecast_bull_balance.csv"], None),
            ("forecast_bear_balance", ["forecast_bear_balance.csv"], None),
            ("forecast_bull_cashflow", ["forecast_bull_cashflow.csv"], None),
            ("forecast_bear_cashflow", ["forecast_bear_cashflow.csv"], None),
        ]
        for key, candidates, stmt_kind in forecast_specs:
            if key in forecasts:
                continue
            for f_dir in f_dirs:
                if not f_dir.exists():
                    continue
                for fname in candidates:
                    recs = _read_csv_records(f_dir / fname)
                    if recs:
                        # Phase 5/6 forecasting/*.csv bundles Base/Bull/Bear scenarios in one file
                        if stmt_kind and any("scenario" in r for r in recs):
                            for sc_name in ("base", "bull", "bear"):
                                sc_key = f"forecast_{sc_name}_{stmt_kind}"
                                sc_rows = [
                                    r for r in recs if str(r.get("scenario", "")).strip().lower() == sc_name
                                ]
                                if sc_rows:
                                    forecasts[sc_key] = sc_rows
                            if key not in forecasts:
                                forecasts[key] = recs
                        else:
                            forecasts[key] = recs
                        break
                if key in forecasts:
                    break

        # Valuation: search both flat proc_dir (NKE) and valuation/ subdir (Phase 5/6)
        v_dirs = [proc_dir, proc_dir / "valuation"]
        for vname in [
            "dcf_valuation_summary.csv",
            "dcf_summary.csv",
            "dcf_scenario_valuation.csv",
            "dcf_sensitivity_per_share.csv",
            "dcf_sensitivity.csv",
            "comps_implied_value_per_share.csv",
            "comps_peer_multiples.csv",
            "residual_income_summary.csv",
            "residual_income_schedule.csv",
            "residual_income_sensitivity.csv",
        ]:
            key = vname.replace(".csv", "")
            for v_dir in v_dirs:
                if not v_dir.exists():
                    continue
                recs = _read_csv_records(v_dir / vname)
                if recs:
                    valuation_details[key] = recs
                    break

        # Industry & Peers
        for iname in ["tech_economics.csv", "fmcg_economics.csv", "hul_annual_report_reconciliation.csv"]:
            recs = _read_csv_records(proc_dir / iname)
            if recs:
                industry[iname.replace(".csv", "")] = recs
        ind_dir = proc_dir / "industry"
        if ind_dir.exists():
            for f in sorted(ind_dir.glob("*.csv")):
                industry[f.stem] = _read_csv_records(f)

    # Cross-industry comparison
    ci_path = Path("data/processed/cross_industry/cross_industry_comparison.csv")
    if ci_path.exists():
        industry["cross_industry_comparison"] = _read_csv_records(ci_path)

    # Phase 7 Forensics
    forensics = []
    f_path = Path("data/processed/forensics/universe/forensic_panel.csv")
    if f_path.exists():
        fdf = pd.read_csv(f_path)
        sub = fdf[fdf["ticker"] == slug].sort_values("fiscal_year")
        forensics = _clean_json(sub.to_dict("records"))
    if not financials.get("canonical_annual_history") and not financials.get("jpm_banking_history"):
        rcp_path = Path("data/processed/forensics/universe/raw_canonical_panel.csv")
        if rcp_path.exists():
            rdf = pd.read_csv(rcp_path)
            sub_r = rdf[rdf["ticker"] == slug].sort_values("fiscal_year")
            if not sub_r.empty:
                financials["canonical_annual_history"] = _clean_json(sub_r.to_dict("records"))

    # Phase 8 NLP & Filings
    ti_dir = Path("data/processed/text_intelligence")
    nlp: dict[str, Any] = {}
    for nname in [
        "filing_metadata.csv",
        "sentiment_company_timeline.csv",
        "guidance_timeline.csv",
        "risk_factor_changes.csv",
        "claim_outcome_validation.csv",
        "text_intelligence_summary.csv",
    ]:
        p = ti_dir / nname
        if p.exists():
            df = pd.read_csv(p)
            sub = df[df["ticker"] == slug] if "ticker" in df.columns else df
            nlp[nname.replace(".csv", "")] = _clean_json(sub.to_dict("records"))

    # Phase 9 Quantitative Research
    bt_dir = Path("data/processed/backtesting")
    quant: dict[str, Any] = {
        "efficiency_tests_ticker": [],
        "signal_validation": _read_csv_records(bt_dir / "signal_validation.csv"),
        "strategy_comparison": _read_csv_records(bt_dir / "strategy_comparison.csv"),
        "robustness_results": _read_csv_records(bt_dir / "robustness_results.csv"),
        "research_summary": _read_json(bt_dir / "research_summary.json"),
    }
    eff_p = bt_dir / "efficiency_tests.csv"
    if eff_p.exists():
        edf = pd.read_csv(eff_p)
        quant["efficiency_tests_ticker"] = _clean_json(edf[edf["ticker"] == slug].to_dict("records"))

    return _clean_json(
        {
            "ticker": t_key,
            "slug": slug,
            "phase10": p10,
            "financials": financials,
            "forecasts": forecasts,
            "valuation_details": valuation_details,
            "industry": industry,
            "forensics": forensics,
            "nlp": nlp,
            "quant": quant,
        }
    )


def _run_job(job_id: str, ticker: str) -> None:
    try:
        manifest = build_integrated_research(ticker)
        with _JOBS_LOCK:
            _JOBS[job_id]["status"] = "completed"
            _JOBS[job_id]["result"] = _clean_json(manifest)
    except Exception as exc:
        with _JOBS_LOCK:
            _JOBS[job_id]["status"] = "failed"
            _JOBS[job_id]["error"] = str(exc)
            _JOBS[job_id]["traceback"] = traceback.format_exc()


class ResearchAPIHandler(BaseHTTPRequestHandler):
    """REST JSON handler for the Phase 11 local frontend."""

    def _cors_origin(self) -> str:
        return os.environ.get("CORS_ORIGIN", "*").strip() or "*"

    def _send_json(self, payload: Any, status: int = 200) -> None:
        body = json.dumps(_clean_json(payload)).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", self._cors_origin())
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_OPTIONS(self) -> None:
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", self._cors_origin())
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()

    def do_GET(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path).rstrip("/")

        if path == "/api/health":
            required = ("NKE", "MSFT", "HINDUNILVR", "JPM", "ADS")
            ir_base = Path("data/processed/integrated_research")
            missing = [
                s for s in required if not (ir_base / s / "company_snapshot.json").is_file()
            ]
            healthy = len(missing) == 0
            self._send_json(
                {
                    "status": "ok" if healthy else "degraded",
                    "backend_frozen": True,
                    "data_processed_present": healthy,
                    "companies_ready": len(required) - len(missing),
                    "missing_companies": missing,
                },
                status=200 if healthy else 503,
            )
            return

        if path == "/api/companies":
            self._send_json({"companies": list_companies()})
            return

        if path.startswith("/api/jobs/"):
            job_id = path.split("/")[-1]
            with _JOBS_LOCK:
                job = _JOBS.get(job_id)
            if not job:
                self._send_json({"error": f"Unknown job_id '{job_id}'"}, status=404)
            else:
                self._send_json(job)
            return

        parts = [p for p in path.split("/") if p]
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "company":
            ticker = parts[2]
            action = parts[3]
            if action == "bundle":
                try:
                    bundle = load_company_bundle(ticker)
                    self._send_json(bundle)
                except ValueError as exc:
                    self._send_json({"error": str(exc)}, status=404)
                return
            if action == "pdf":
                try:
                    bundle = load_company_bundle(ticker)
                    data = generate_research_report_pdf_bytes(bundle)
                except Exception as exc:
                    self._send_json({"error": f"PDF generation failed: {exc}"}, status=500)
                    return
                self.send_response(200)
                self.send_header("Content-Type", "application/pdf")
                self.send_header("Content-Disposition", f'inline; filename="{ticker}_Equity_Research_Report.pdf"')
                self.send_header("Content-Length", str(len(data)))
                self.send_header("Access-Control-Allow-Origin", self._cors_origin())
                self.end_headers()
                self.wfile.write(data)
                return

        self._send_json({"error": f"Not found: {path}"}, status=404)

    def do_POST(self) -> None:
        parsed = urlparse(self.path)
        path = unquote(parsed.path).rstrip("/")
        length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else "{}"
        try:
            body = json.loads(raw_body) if raw_body.strip() else {}
        except json.JSONDecodeError:
            body = {}

        parts = [p for p in path.split("/") if p]
        if len(parts) == 4 and parts[0] == "api" and parts[1] == "company":
            ticker = parts[2]
            action = parts[3]
            if action == "run":
                job_id = str(uuid.uuid4())[:12]
                with _JOBS_LOCK:
                    _JOBS[job_id] = {"job_id": job_id, "ticker": ticker, "status": "running"}
                _EXECUTOR.submit(_run_job, job_id, ticker)
                self._send_json({"job_id": job_id, "ticker": ticker, "status": "running"}, status=202)
                return
            if action == "macro-shock":
                try:
                    macro_code = str(body.get("macro_code", "DGS10"))
                    shock_bps = float(body.get("shock_bps", 100.0))
                    ctx = build_research_context(ticker)
                    macro_map = build_macro_driver_map(ctx)
                    asm_df, _, _ = build_assumption_register(ctx, macro_map)
                    _, bridge = build_scenario_and_valuation_bridge(ctx, macro_map, asm_df)
                    shock = propagate_macro_shock_to_valuation(ctx, bridge, macro_code, shock_bps)
                    self._send_json(shock)
                except Exception as exc:
                    self._send_json({"error": str(exc)}, status=400)
                return

        self._send_json({"error": f"Not found: {path}"}, status=404)

    def log_message(self, format: str, *args: Any) -> None:  # noqa: A002
        return


def serve(host: str = "127.0.0.1", port: int = 8000) -> None:
    """Start the local Phase 11 backend API server."""
    server = ThreadingHTTPServer((host, port), ResearchAPIHandler)
    print(f"[api.server] Serving Equity Research API on http://{host}:{port}")
    server.serve_forever()


def main() -> None:
    parser = argparse.ArgumentParser(description="Run local Equity Research Platform API server.")
    parser.add_argument("--host", default=os.environ.get("HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "8000")))
    args = parser.parse_args()
    serve(args.host, args.port)


if __name__ == "__main__":
    main()
