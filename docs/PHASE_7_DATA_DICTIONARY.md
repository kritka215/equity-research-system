# Phase 7 — Forensic Data Dictionary

## 1. Provenance Columns (`data/processed/forensics/data_quality/sec_source_provenance.csv`)
| Field | Type | Description |
|---|---|---|
| `ticker` | str | US equity ticker |
| `cik` | str | 10-digit SEC CIK |
| `fiscal_year` | int | Assigned fiscal year |
| `period_end` | str | Balance-sheet / period end date (`YYYY-MM-DD`) |
| `filing_date` | str | Earliest `10-K` filing date (`YYYY-MM-DD`, point-in-time vintage) |
| `accession_number` | str | SEC EDGAR accession number |
| `xbrl_tag` | str | Source `us-gaap:*` XBRL tag |
| `unit` | str | `USD_M` or `shares_M` |
| `original_reported_value` | float | Earliest `10-K` reported value (USD millions / shares millions) |
| `latest_restated_value` | float | Latest `10-K` comparative value for the same period end |
| `restated_flag` | bool | `True` if `|latest - original| > $1M` |
| `data_quality_status` | str | `valid`, `partial`, `missing_input`, `not_applicable`, `invalid_denominator`, `requires_review` |

## 2. Panel & Component Outputs (`data/processed/forensics/`)
- `universe/raw_canonical_panel.csv`: Canonical financial inputs + point-in-time `fye_share_price` and `market_cap`.
- `universe/forensic_panel.csv`: Unified company-year panel joining Beneish, Sloan, Piotroski, Altman, and Reality-Check counts.
- `components/beneish_scores.csv`: `dsri`, `gmi`, `aqi`, `sgi`, `depi`, `sgai`, `tata`, `lvgi`, `m_score`, `screening_flag`, `extreme_ratio_flag`.
- `components/sloan_accruals.csv`: `accrual_ratio`, `cash_conversion`, `cumulative_cash_conversion`, `high_accrual_streak_years`.
- `components/piotroski_scores.csv`: `f1_roa_pos` .. `f9_at_higher`, `f_score_total`, `f_score_partial`, `signals_available`.
- `components/altman_scores.csv`: `formulation`, `x1`..`x5`, `z_score`, `distress_zone`.
- `reality_checks/reality_check_flags.csv`: Triggered rules (`RC-A1`..`RC-I1`), `metric_value`, `threshold`, `deviation`, `severity`, `explanation`.
