# Phase 4 — Final Validation & Quantitative Audit
## Nike (NKE) Industry & Competitive Intelligence (`as_of: 2026-11-20`)

**Audit Date:** 2026-12-04  
**Scope:** Independent validation of Stage 1–3 code, normalized data, peer benchmarking, tariff sensitivities, brand proxies, forecast bridge, macro/industry data, source provenance, and 38-test regression suite.

---

## 1. Peer Benchmarking Audit — **PASS**
- **Asynchronous Fiscal Year-Ends Disclosed:** `period_end` is explicitly preserved and displayed in `peer_financial_benchmarking.csv` and `industry_intelligence_report.md`:
  - `LULU`: `2025-02-02` (52-week Jan/Feb FYE)
  - `DECK`, `UAA`: `2025-03-31` (March FYE); `VFC`: `2025-03-29`
  - `NKE`: `2025-05-31` (May FYE)
  - `ADS.DE`, `PUM.DE`, `ONON`, `COLM`: `2025-12-31` (Dec FYE)
- **Accounting & Currency Comparability:**
  - `ADS.DE` & `PUM.DE` EUR flows translated via fiscal-period average `DEXUSEU` (`1.082–1.13x`), stocks via period-end `DEXUSEU`. FY2024–FY2025 revenues and operating profit verified against official Annual Reports (`IFRS_16_Official_Report_Verified`); unverified `yfinance` balance-sheet items labeled `IFRS_16_Secondary_yfinance_Unverified`.
  - `ONON` CHF flows/stocks translated via `1 / DEXSZUS`; reported EBITDA (`16.74%`) and lease-adjusted EBITDA proxy (`14.42%`, `EBITDA - lease_payments`) kept separate. `ADS.DE`/`PUM.DE` lease-adjusted EBITDA left `NaN` (`Not_Comparable`).

---

## 2. Tariff Sensitivity Audit — **PASS**
- **Statutory Sources & Effective Dates Verified (`verified_tariff_schedule.csv`):**
  - `6404.11` Vietnam MFN (`20.0%`, `2024-01-01`, `hts.usitc.gov`)
  - `6403.99` Vietnam Leather MFN (`8.5%`, `2024-01-01`, `hts.usitc.gov`)
  - `6404.11` China MFN + Sec 301 (`27.5%`, `2019-09-01`, `ustr.gov`)
  - `6404.11` China EO +10% (`37.5%`, `2025-02-04`, `whitehouse.gov`)
  - `6404.11` Vietnam Reciprocal (`46.0%`, announced `2025-04-02`, paused `2025-04-09`, `whitehouse.gov`)
- **Mathematical Reproduction (`NKE` FY26 `revenue = $46,398M`, `cost_of_revenue = $26,487M`):**
  - Assumptions: `us_revenue_share = 0.42`, `customs_value_to_cogs = 0.65`, `Vietnam Footwear unit_share = 0.50` (FY24 10-K Item 1).
  - `estimated_customs_base = 26,487 * 0.42 * 0.50 * 0.65 = $3,615.48M` (CSV: `$3,615.5M`).
  - `+10%`: `$361.55M` → `-361.55 / 46,398 * 10,000 = -77.92 bps` (CSV: `-77.9 bps`).
  - `+25%`: `$903.87M` → `-194.81 bps` (CSV: `-194.8 bps`).
  - `+46%`: `$1,663.12M` → `-358.45 bps` (CSV: `-358.4 bps`).
  - `China Footwear +10%` (`0.18` unit share): `$1,301.57M` base, `$130.16M` cost → `-28.05 bps` (CSV: `-28.1 bps`).
- **Qualification:** Strictly **unmitigated, zero-pass-through hypothetical sensitivities** (`MODELLED_SENSITIVITY_NOT_REPORTED_COST`), not reported company costs.

---

## 3. Brand & Pricing-Power Audit — **PASS**
- `gross_margin` and `dio_days` are explicitly qualified as **financial proxies**, not standalone proof of pricing power (confounded by DTC vs wholesale channel mix and category mix). Unavailable direct brand metrics (NPS, brand-equity surveys, resale premiums, full-price sell-through %) are documented as unavailable rather than fabricated.

---

## 4. Forecast Bridge Audit (`PENDING_ANALYST_REVIEW`) — **PASS**

| Bridge ID | Driver / Year | Baseline | Proposed | Mechanism & Evidence | Status / Classification |
|---|---|---:|---:|---|---|
| **BR-01** | `gross_margin` (FY27 Base) | `42.80%` | `42.05%` (`-75 bps`) | `EV-02` (`USITC HTS` + FY24 Item 1): Unmitigated `+10%` Vietnam footwear tariff shock (`-77.9 bps` modelled). | **Hypothetical Sensitivity Scenario** (`PENDING_ANALYST_REVIEW`) |
| **BR-02** | `revenue_growth` (FY27 Base) | `-8.00%` | `-9.00%` (`-100 bps`) | `EV-01` (SEC/IR FY25 peers): Specialist challengers (`ONON`, `DECK`, `LULU`) compounding at `12–24%` EBIT margins while `NKE` resets franchises. | **Operational Monitoring Proposal** (`PENDING_ANALYST_REVIEW`) |
| **BR-03** | `dio_days` (FY29 Base) | `103.3d` | `95.0d` (`-8.3d`) | `EV-03` (`NKE` vs `DECK 86.1d`): Normalization target if Win Now inventory cleanup succeeds. | **Operational Monitoring Proposal** (`PENDING_ANALYST_REVIEW`) |

- Verified `data/processed/nke/forecasting/forecast_assumptions.csv` and all Phase 1–2 files are **100% unmodified**.

---

## 5. Macro & Industry Data Audit — **PASS**
- Exact latest FRED observation dates recorded (`RSCCAS`, `RSAFS`, `CPIAUCSL`: `2026-10-01`; `PCE`, `PCOTTINDUSDM`: `2026-09-01`; `DCOILWTICO`: `2026-11-17`).
- `2026` explicitly flagged `is_partial_year = True`.
- `RSCCAS` strictly labeled a **US retail demand proxy**; global TAM remains `UNAVAILABLE`.

---

## 6. Source & Regression Audit — **PASS**
- All 14 fields of `industry_evidence_register.csv` validated programmatically; official SEC/Annual Report/FRED/USITC sources separated from secondary `yfinance` extracts.
- Full test suite (`.\.venv\Scripts\python.exe -m pytest tests/ -v`): **38 passed, 0 failed** (`6.75s`) — all **28 existing Phase 1–3 tests** remain unchanged and pass, plus **10 Phase 4 tests** pass.

**FINAL AUDIT VERDICT: PHASE 4 SIGNED OFF.**
