"""Ingest real 10-K and 10-Q primary filing HTMLs from SEC EDGAR."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time
from typing import Any

import pandas as pd
import requests

from erp_core.text_intelligence.common import (
    ensure_dir,
    load_text_intelligence_config,
    load_universe_companies,
    make_deterministic_id,
)
from src.ingestion.sec_client import fetch_company_submissions


def _extract_recent_filings(
    submissions: dict[str, Any],
    forms: set[str],
    min_filing_date: str,
    max_10k: int,
    max_10q: int,
) -> list[dict[str, Any]]:
    recent = submissions.get("filings", {}).get("recent", {})
    form_list = recent.get("form", [])
    acc_list = recent.get("accessionNumber", [])
    fdate_list = recent.get("filingDate", [])
    rdate_list = recent.get("reportDate", [])
    pdoc_list = recent.get("primaryDocument", [])

    selected: list[dict[str, Any]] = []
    counts = {"10-K": 0, "10-Q": 0}

    for form, acc, fdate, rdate, pdoc in zip(form_list, acc_list, fdate_list, rdate_list, pdoc_list):
        if form not in forms:
            continue
        if fdate < min_filing_date:
            continue
        if not pdoc or not acc:
            continue
        limit = max_10k if form == "10-K" else max_10q
        if counts.get(form, 0) >= limit:
            continue
        counts[form] = counts.get(form, 0) + 1
        selected.append(
            {
                "form_type": form,
                "accession_number": acc,
                "filing_date": fdate,
                "period_end": rdate or fdate,
                "primary_document": pdoc,
            }
        )
    return selected


def ingest_filings(
    config_path: str | Path = "config/text_intelligence.yaml",
    tickers: list[str] | None = None,
) -> pd.DataFrame:
    """Fetch and cache 10-K / 10-Q primary HTML filings for configured universe companies."""
    cfg = load_text_intelligence_config(config_path)
    companies = load_universe_companies(cfg)
    if tickers:
        wanted = {t.upper() for t in tickers}
        companies = [c for c in companies if c.get("ticker", "").upper() in wanted]

    sec_cfg = cfg.get("sec_edgar", {})
    cache_dir = ensure_dir(sec_cfg.get("raw_cache_dir", "data/raw/sec/filings"))
    headers = {
        "User-Agent": sec_cfg.get(
            "user_agent",
            "EquityResearchSystem Kritika Bharadia kritikabharadia215@gmail.com",
        ),
        "Accept-Encoding": "gzip, deflate",
    }
    rate_limit = float(sec_cfg.get("rate_limit_seconds", 0.2))
    timeout = int(sec_cfg.get("request_timeout_seconds", 30))
    forms = set(sec_cfg.get("forms", ["10-K", "10-Q"]))
    min_date = str(sec_cfg.get("min_filing_date", "2021-01-01"))
    max_10k = int(sec_cfg.get("max_10k_per_company", 4))
    max_10q = int(sec_cfg.get("max_10q_per_company", 4))

    rows: list[dict[str, Any]] = []
    session = requests.Session()

    for comp in companies:
        ticker = comp["ticker"]
        cik = str(comp["cik"]).zfill(10)
        cik_int = str(int(cik))
        comp_dir = ensure_dir(cache_dir / ticker)
        sub_cache = comp_dir / f"{ticker}_submissions.json"

        if sub_cache.exists():
            submissions = json.loads(sub_cache.read_text(encoding="utf-8"))
        else:
            submissions = fetch_company_submissions(cik)
            sub_cache.write_text(json.dumps(submissions), encoding="utf-8")
            time.sleep(rate_limit)

        filings = _extract_recent_filings(submissions, forms, min_date, max_10k, max_10q)
        for item in filings:
            acc = item["accession_number"]
            acc_nodash = acc.replace("-", "")
            pdoc = item["primary_document"]
            safe_doc_name = Path(pdoc).name
            local_path = comp_dir / f"{acc}_{safe_doc_name}"
            source_url = f"https://www.sec.gov/Archives/edgar/data/{cik_int}/{acc_nodash}/{pdoc}"

            download_status = "cached"
            if not local_path.exists() or local_path.stat().st_size == 0:
                resp = session.get(source_url, headers=headers, timeout=timeout)
                if resp.status_code == 200 and len(resp.content) > 500:
                    local_path.write_bytes(resp.content)
                    download_status = "downloaded"
                else:
                    download_status = f"http_{resp.status_code}"
                time.sleep(rate_limit)

            period_end = item["period_end"]
            fiscal_year = int(period_end[:4]) if period_end and len(period_end) >= 4 else None
            doc_id = make_deterministic_id(ticker, item["form_type"], acc)

            rows.append(
                {
                    "doc_id": doc_id,
                    "ticker": ticker,
                    "company_name": comp.get("name", ticker),
                    "cik": cik,
                    "sector": comp.get("sector", "Unknown"),
                    "form_type": item["form_type"],
                    "accession_number": acc,
                    "filing_date": item["filing_date"],
                    "period_end": period_end,
                    "fiscal_year": fiscal_year,
                    "primary_document": safe_doc_name,
                    "source_url": source_url,
                    "local_path": str(local_path).replace("\\", "/"),
                    "download_status": download_status,
                }
            )

    manifest = pd.DataFrame(rows)
    manifest_path = cache_dir / "ingestion_manifest.csv"
    manifest.to_csv(manifest_path, index=False)
    print(f"[ingest_filing_text] Saved {len(manifest)} filing records to {manifest_path}")
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest SEC 10-K / 10-Q filings for Phase 8.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    parser.add_argument("--tickers", nargs="*", default=None)
    args = parser.parse_args()
    ingest_filings(args.config, args.tickers)


if __name__ == "__main__":
    main()
