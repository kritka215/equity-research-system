# NIKE (NKE) PHASE 2 — FINANCIAL FORECASTING METHODOLOGY

**Generated:** 2026-11-23
**Fiscal Horizon:** FY2027 – FY2031 (5-Year Explicit Forecast Period)
**Historical Anchor:** FY2026 10-K (revenue $46,398M; operating income $3,797M; net income $3,108M)
**Model Architecture:** Driver-based, fully closed-loop three-statement forecast. No artificial plugs.
**Phase 1 Integration:** WACC 8.78%, terminal growth 2.5%, net debt $-1,085.0M sourced from Phase 1 outputs. **Valuation date:** 2026-11-20.

---

## 1. Architecture and Integration

The Phase 2 model is built on `erp_core/forecast.py` — the company-agnostic three-statement engine.
Nike-specific business assumptions are stored in `src/forecasting/build_forecast.py` (SCENARIO_DRIVERS
and SEGMENT_DATA dictionaries), completely separated from the engine logic.

The model produces three fully integrated statements:

| Statement | Linkages |
|-----------|----------|
| Income Statement | Revenue × drivers → EBIT → Net Income |
| Balance Sheet | Net income → retained earnings; CapEx - D&A → PP&E; WC drivers → AR, Inventory, AP |
| Cash Flow | NI + D&A + SBC - ΔNWC = CFO; -CapEx = CFI; borrowing/dividends/buybacks = CFF |

Balance sheet identity (Assets = Liabilities + Equity) holds in every year and scenario.
Maximum balance error across all 15 year-scenario combinations: **1.09e-11** (effectively zero).

---

## 2. Nike Business Context — FY2026 Situation

Nike entered FY2027 in operational transition:
- CEO Elliott Hill returned in October 2024, articulating a "Win Now" strategy
- FY2026 revenue declined -0.2% to $46,398M from $46,309M in FY2025 (itself down -9.8%)
- Gross margin compressed to 42.9% from prior-peak of 46.0% (FY2022)
- Operating margin fell to 8.2% (FY2026) from a peak of 15.6% (FY2016)
- Digital DTC had been over-promoted; full-price sell-through discipline being restored
- Classic franchise (Air Force 1, Dunk, Air Jordan 1) supply cutbacks were underway

---

## 3. Revenue Assumptions — Base Case

| Year  | Growth  | Revenue ($M) | Key Driver |
|-------|---------|-------------|-----------|
| FY2027 | -8.0%  | $42,686M   | Franchise pruning; wholesale destocking; DTC pullback |
| FY2028 | -1.2%  | $42,195M   | Bottoming; running innovation begins to contribute |
| FY2029 | +3.3%  | $43,601M   | Performance platforms gaining distribution |
| FY2030 | +4.3%  | $45,494M   | Full recovery; EMEA and China improving |
| FY2031 | +6.3%  | $48,363M   | Operating momentum; NBA/Olympics sponsorship value |

**Geographic segment assumptions:**
- North America (-7% FY27): Wholesale destocking; lifestyle brand repositioning
- EMEA (-7% FY27): European consumer weakness; FX headwinds
- Greater China (-12% FY27): Deepest near-term pain from local brand competition + tariff risk
- APLA (-8.5% FY27): India and Southeast Asia mixed; Emerging market slowdown risk

**Limitations:** Nike does not issue formal revenue guidance. Segment projections are
our assumptions, anchored on Nov 2026 Investor Day disclosures but not confirmed by management.

---

## 4. Margin and Expense Assumptions — Base Case

| Driver | FY2026A | FY2027E | FY2028E | FY2029E | FY2030E | FY2031E | Rationale |
|--------|---------|---------|---------|---------|---------|---------|-----------|
| Gross Margin | 42.9% | 42.8% | 43.3% | 44.0% | 44.8% | 45.5% | Full-price recovery + freight |
| SG&A % Rev | 34.7% | 34.7% | 34.2% | 33.6% | 33.0% | 32.5% | Operating leverage |
| EBIT Margin | 8.2% | 8.1% | 9.1% | 10.4% | 11.8% | 13.0% | Margin recovery path |
| Tax Rate | 20.3% | 20.3% | 20.3% | 20.3% | 20.3% | 20.3% | FY2026 effective rate |
| D&A % Rev | 1.61% | 1.61% | 1.61% | 1.61% | 1.61% | 1.61% | 5-year historical avg |
| CapEx % Rev | 1.47% | 1.47% | 1.47% | 1.47% | 1.47% | 1.47% | 5-year historical avg |

**Key assumptions:**
- Base gross margin rises to 45.5% by FY2031. Bull reaches 47.2%, above the cited
  FY2022 historical peak of 46.0%; this is an upside stress assumption, not a base-case anchor.
- SG&A is modelled as a percentage of revenue: 34.7% in FY2027, declining to 32.5%
  by FY2031. Because revenue falls in FY2027, this does not imply SG&A is flat in dollars.
- Tax rate anchored at FY2026 actual; not adjusted for geographic mix shifts

---

## 5. Working Capital and Balance Sheet

Working capital ratios anchored on FY2024-2026 historical average:
- **DSO:** 46.6 days (on revenue) — consistent with Nike's direct billing terms
- **DIO:** 103.3 days (on COGS) — slightly elevated vs FY2016-2019 norm of 91-96 days
- **DPO:** 49.6 days (on COGS) — below historical peaks; room for improvement
- **CCC:** 100.3 days

Implicit assumptions:
- Short-term investments ($1,464M) held flat at FY2026 level (conservative: STI is managed separately)
- Operating lease liabilities ($3,091M) held flat (consistent with Phase 1 bridge excluding leases from net debt)
- Other liabilities ($8,912M) held flat in absolute terms
- Net borrowing assumed zero (debt flat at $7,942M); no revolver needed as cash balances are strongly positive

**Balance sheet integrity:** Assets = Liabilities + Equity in every period with maximum error < 1e-9.

---

## 6. Free Cash Flow (Base Case)

| Year | NOPAT | +D&A | -CapEx | -ΔNWC | FCFF | FCFF Margin |
|---|---:|---:|---:|---:|---:|---:|
| FY2027 | $2,755.3M | $687.2M | -$627.5M | +790.0M | $3,605.1M | 8.5% |
| FY2028 | $3,059.9M | $679.3M | -$620.3M | +135.0M | $3,254.0M | 7.7% |
| FY2029 | $3,613.5M | $702.0M | -$640.9M | -251.7M | $3,422.8M | 7.8% |
| FY2030 | $4,277.9M | $732.4M | -$668.7M | -343.9M | $3,997.6M | 8.8% |
| FY2031 | $5,009.8M | $778.6M | -$710.9M | -548.9M | $4,528.7M | 9.4% |

Cumulative 5-year FCFF (Base): ~$18,808M

---

## 7. Scenario Comparison

| Metric | Bear | Base | Bull |
|--------|------|------|------|
| **5Y Revenue CAGR** | **-2.74%** | **0.83%** | **3.69%** |
| FY2031 Revenue ($M) | $40,371.8M | $48,358.7M | $55,601.3M |
| FY2031 Gross Margin | 43.00% | 45.50% | 47.20% |
| FY2031 EBIT Margin | 8.80% | 13.00% | 16.20% |
| FY2031 Net Income ($M) | $2,856.3M | $5,163.3M | $7,423.3M |
| FY2031 Diluted EPS | $1.93 | $3.63 | $5.41 |
| Cumulative 5Y FCFF ($M) | $11,900.2M | $18,808.2M | $25,287.5M |
| FY2031 Ending Cash ($M) | $15,788.4M | $15,824.8M | $14,083.8M |
| **DCF Implied Value/Share** | **$27.75** | **$44.32** | **$61.51** |
| Upside vs $32.92 | -15.7% | 34.6% | 86.8% |

**WACC used:** 8.78% (Phase 1 validated); **Terminal growth:** 2.5%
**Net debt bridge:** $-1,085.0M (Phase 1 methodology; negative denotes net cash)

---

## 8. Scenario Economic Narratives

### Bear Case (-8.0% 5Y CAGR revenue from Base)
- Tariff escalation (US-China trade tensions): COGS increases +100bps
- Greater China consumer boycott deepens (-12% FY27, slow recovery)
- Wholesale partners delay shelf-space restoration
- Full-price sell-through improvement stalls; promotional discounting persists
- Gross margin stays compressed 41.2%-43.0% through FY31
- Management conserves cash: buybacks suspended entirely
- Bear DCF implied value: **$27.75/share**

### Base Case (Management turnaround execution)
- Elliott Hill "Win Now" program broadly on track
- Wholesale relationships repaired by FY28; shelf-space restored FY29-31
- Performance running (Pegasus 41, Vomero) + basketball (Book, Sabrina) gain traction
- China recovers to FY24 levels by FY31 (-12% FY27 trough, then +2-4% pa)
- Gross margin recovery to 45.5% by FY31 on full-price mix and freight savings
- Base DCF implied value: **$44.32/share**

### Bull Case (Accelerated execution + market share recovery)
- Faster-than-expected wholesale restoration and China recovery
- Full-price sell-through drives gross margin to 47.2% by FY31 (above historical peak)
- SG&A ratio falls to 31.0%; EBIT margin reaches 16.2% (vs 13.0% Base)
- Aggressive buyback program (-1.5%/yr net share count reduction)
- Bull DCF implied value: **$61.51/share**

---

## 9. Limitations and Unresolved Issues

1. **No formal revenue guidance:** Nike does not provide annual revenue guidance. All revenue
   projections are our independent estimates anchored on management commentary.

2. **Segment data and reconciliation:** FY2024 historical product, geography and channel
   subtotals do not all equal consolidated revenue. The segment CSV therefore reports explicit
   unallocated reconciliation amounts; these are not presented as reported business segments.
   FY2026 segment inputs remain preliminary and should be checked against the final filing.

3. **Interest income treatment:** Interest income is computed on opening cash + STI at a
   flat yield (Base: 4.0%). Actual yield depends on duration of investments.

4. **Share-count / buyback modelling:** `share_change` is an independent net diluted-share
   change assumption. It is not mechanically calculated from buyback dollars, repurchase price,
   or SBC issuance. Buyback cash outflows and share-count change are therefore separate model
   drivers; do not interpret the assumed share reduction as a precise buyback-derived forecast.

5. **Lease liabilities held flat:** Operating lease liability ($3,091M) is held at FY2026
   balance. Nike's actual lease portfolio may grow or shrink with retail footprint decisions.

6. **China tail risk not fully captured:** Bear scenario reduces China revenue -12% in FY27
   but does not model a prolonged boycott / market exit scenario.

7. **Gross margin bull case (47.2%) exceeds historical peak:** This requires confirmation
   from management guidance before being treated as a central scenario.

---

## 10. Reproduction Commands

```bash
# Phase 2 forecasting engine
.venv\Scripts\python.exe src\forecasting\build_forecast.py

# Phase 1 valuation (unchanged / frozen)
.venv\Scripts\python.exe src\valuation\build_valuation.py

# Full existing pipeline (erp_core)
.venv\Scripts\python.exe scripts\run_company.py --ticker NKE

# Test suite (run all discovered tests; count depends on repository version)
.venv\Scripts\python.exe -m pytest tests/ -v
```
