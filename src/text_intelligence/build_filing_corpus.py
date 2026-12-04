"""Build paragraph-level SEC filing corpus and document metadata outputs."""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

import pandas as pd

from erp_core.text_intelligence.common import (
    ensure_dir,
    load_text_intelligence_config,
    make_deterministic_id,
)
from erp_core.text_intelligence.filing_parser import parse_filing_sections
from erp_core.text_intelligence.schemas import (
    FILING_CORPUS_COLUMNS,
    FILING_METADATA_COLUMNS,
    validate_required_columns,
)


def build_corpus(config_path: str | Path = "config/text_intelligence.yaml") -> tuple[pd.DataFrame, pd.DataFrame]:
    """Parse cached SEC filing HTMLs into filing_corpus.parquet and filing_metadata.csv."""
    cfg = load_text_intelligence_config(config_path)
    cache_dir = Path(cfg.get("sec_edgar", {}).get("raw_cache_dir", "data/raw/sec/filings"))
    out_dir = ensure_dir(cfg.get("outputs", {}).get("base_dir", "data/processed/text_intelligence"))
    parse_cfg = cfg.get("parsing", {})
    min_chars = int(parse_cfg.get("min_paragraph_chars", 60))
    max_chars = int(parse_cfg.get("max_paragraph_chars", 8000))

    manifest_path = cache_dir / "ingestion_manifest.csv"
    if not manifest_path.exists():
        raise FileNotFoundError(f"Ingestion manifest not found: {manifest_path}")
    manifest = pd.read_csv(manifest_path, dtype={"cik": str})

    meta_rows: list[dict[str, Any]] = []
    corpus_rows: list[dict[str, Any]] = []

    for _, row in manifest.iterrows():
        local_path = Path(str(row["local_path"]))
        if not local_path.exists():
            meta_rows.append(
                {
                    **{k: row.get(k) for k in FILING_METADATA_COLUMNS if k in row},
                    "sections_extracted": "",
                    "total_paragraphs": 0,
                    "total_words": 0,
                    "parse_status": "missing_local_file",
                }
            )
            continue

        raw_html = local_path.read_text(encoding="utf-8", errors="ignore")
        sections = parse_filing_sections(
            raw_html,
            form_type=str(row["form_type"]),
            is_html=True,
            min_paragraph_chars=min_chars,
            max_paragraph_chars=max_chars,
        )

        total_paras = 0
        total_words = 0
        sec_codes: list[str] = []

        for sec in sections:
            sec_codes.append(sec.section_code)
            for idx, para in enumerate(sec.paragraphs):
                wc = len(para.split())
                total_paras += 1
                total_words += wc
                pid = make_deterministic_id(row["doc_id"], sec.section_code, idx)
                corpus_rows.append(
                    {
                        "paragraph_id": pid,
                        "doc_id": row["doc_id"],
                        "ticker": row["ticker"],
                        "sector": row["sector"],
                        "form_type": row["form_type"],
                        "accession_number": row["accession_number"],
                        "filing_date": row["filing_date"],
                        "period_end": row["period_end"],
                        "fiscal_year": int(row["fiscal_year"]) if pd.notna(row["fiscal_year"]) else None,
                        "section_code": sec.section_code,
                        "section_name": sec.section_name,
                        "paragraph_index": idx,
                        "text": para,
                        "word_count": wc,
                        "char_count": len(para),
                    }
                )

        parse_status = "parsed" if total_paras > 0 else "no_sections_matched"
        meta_rows.append(
            {
                "doc_id": row["doc_id"],
                "ticker": row["ticker"],
                "company_name": row["company_name"],
                "cik": row["cik"],
                "sector": row["sector"],
                "form_type": row["form_type"],
                "accession_number": row["accession_number"],
                "filing_date": row["filing_date"],
                "period_end": row["period_end"],
                "fiscal_year": int(row["fiscal_year"]) if pd.notna(row["fiscal_year"]) else None,
                "primary_document": row["primary_document"],
                "source_url": row["source_url"],
                "local_path": row["local_path"],
                "sections_extracted": "|".join(sec_codes),
                "total_paragraphs": total_paras,
                "total_words": total_words,
                "parse_status": parse_status,
            }
        )

    meta_df = pd.DataFrame(meta_rows, columns=FILING_METADATA_COLUMNS)
    corpus_df = pd.DataFrame(corpus_rows, columns=FILING_CORPUS_COLUMNS)

    validate_required_columns(meta_df, FILING_METADATA_COLUMNS, "filing_metadata")
    validate_required_columns(corpus_df, FILING_CORPUS_COLUMNS, "filing_corpus")

    meta_df.to_csv(out_dir / "filing_metadata.csv", index=False)
    corpus_df.to_parquet(out_dir / "filing_corpus.parquet", index=False)
    print(
        f"[build_filing_corpus] Wrote {len(meta_df)} filings and {len(corpus_df)} paragraphs to {out_dir}"
    )
    return corpus_df, meta_df


def main() -> None:
    parser = argparse.ArgumentParser(description="Build Phase 8 filing corpus.")
    parser.add_argument("--config", default="config/text_intelligence.yaml")
    args = parser.parse_args()
    build_corpus(args.config)


if __name__ == "__main__":
    main()
