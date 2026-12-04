# Phase 10 — Validation & Audit Report

## 1. Scope & Test Results
- **Test Suite (`tests/integrated_research/`):** 4 unit & integration test modules covering orchestration/routing (`test_orchestration.py`), macro transmission & assumption lineage (`test_macro_and_assumptions.py`), thesis propositions & versioned evidence monitor (`test_thesis_and_evidence.py`), and JSON/Markdown/PDF consistency (`test_valuation_and_report.py`).
- **Full Regression Suite:** `.\.venv\Scripts\python.exe -m pytest tests/ -q` -> **117/117 passed** (`113` frozen Phases 1–9 tests + `4` Phase 10 tests).
- **Frozen Phases 1–9 Integrity:** Verified unmodified via `git status`.

## 2. Multi-Business-Model End-to-End Validation Results
Executed `python -m src.integrated_research.build_integrated_research --ticker <T>` across all 5 validation archetypes:

| Ticker | Currency | Valuation Method | Base Value vs Market Price | Assumptions | Evidence (+ / -) | PDF | Conclusion |
|---|---|---|---|---:|---:|---|---|
| `NKE` | `USD` | `dcf_fcff_and_comps` | `$46.63` vs `$32.92` (`+41.7%`) | 11 | 15 (`+0 / -4`) | Yes | `Potentially attractive but requiring further evidence` |
| `MSFT` | `USD` | `dcf_fcff_and_comps` | `$371.02` vs `$484.52` (`-23.4%`) | 9 | 15 (`+3 / -4`) | Yes | `Unattractive` |
| `HINDUNILVR.NS` | `INR` | `dcf_fcff_and_comps` (Provisional) | `₹946.80` vs `₹2,052.50` (`-53.9%`) | 7 | 2 (`+1 / -1`) | Yes | `Insufficient evidence` |
| `JPM` | `USD` | `residual_income_banking` | `$264.25` vs `$310.53` (`-14.9%`) | 2 | 0 (`+0 / -0`) | Yes | `Fairly valued` |
| `ADS.DE` | `EUR` | `dcf_fcff_and_comps` (Provisional) | `€301.46` vs `€165.00` (`+82.7%`) | 8 | 2 (`+2 / -0`) | Yes | `Potentially attractive but requiring further evidence` |

## 3. Remaining Upstream Limitations
- **Phase 8 NLP Coverage:** Only `12` US non-financial companies (`2023–2026`); `FinBERT` remains `unavailable_dependency` and `100` human-validation rows remain `pending_human_annotation`.
- **Phase 5/6 Provisional Valuations:** `ADS.DE` and `HINDUNILVR.NS` DCFs carry provisional caveats documented in Phases 5–6.
- **Evidence Monitor Scope:** Processes local SEC filings, forensic panels, and FRED series reproducibly; does not continuously poll external news feeds.
