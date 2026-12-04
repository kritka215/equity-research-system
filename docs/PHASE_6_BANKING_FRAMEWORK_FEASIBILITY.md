# Phase 6 — Banking Framework Feasibility Study (Reference: JPMorgan Chase)

**Date:** 2026-12-04  
**Scope:** Architectural and financial-methodology feasibility study evaluating whether the current Equity Research & Valuation Platform (`erp_core/`) can accommodate commercial & investment banks (reference institution: **JPMorgan Chase & Co., `JPM`**), and specifying the required target architecture for a future banking phase.

---

## 1. Executive Conclusion

**No — banking financial statements MUST NOT be forced through the existing industrial/corporate `erp_core` schema, forecasting engine, or FCFF DCF engine.**  
Attempting to map a bank into `erp_core/schema.py` (`cost_of_revenue`, `inventory`, `ppe_net`, `capex`, `working_capital`, `total_debt`, `fcff`) is conceptually invalid because:
1. **Debt is raw material, not capital structure:** Customer deposits (`~$2.4T+` at JPM) and wholesale funding are operating liabilities that generate Net Interest Income (NII), not financing debt to be deducted in an EV-to-Equity bridge.
2. **Working capital and CapEx are meaningless:** Banks carry zero inventory, minimal PP&E, and no industrial working-capital cycle (`DSO`/`DIO`/`DPO`).
3. **Free Cash Flow to the Firm (FCFF) is undefined:** Cash flows to debt holders (interest on deposits/debt) are core operating cash flows, and regulatory capital retention (CET1) — not physical CapEx — governs distributable cash flows.

---

## 2. Structural Differences: Industrial Core vs Banking Requirements

### 2.1 Financial Statement Schema (`erp_core/schema.py` vs Required Bank Schema)
| Dimension | Current Industrial Schema | Required Banking Schema (`erp_core/banking/schema.py`) |
|---|---|---|
| **Top Line** | `revenue`, `cost_of_revenue`, `gross_profit` | `interest_income`, `interest_expense`, `net_interest_income (NII)`, `non_interest_income` (`trading_income`, `ib_fees`, `asset_mgmt_fees`, `card_fees`), `total_managed_revenue` |
| **Credit Costs** | N/A | `provision_for_credit_losses (PCL)`, `net_charge_offs (NCO)`, `allowance_for_credit_losses (ACL)` |
| **Operating Costs** | `sga`, `da`, `sbc` | `compensation_expense`, `tech_and_comms`, `occupancy`, `total_non_interest_expense` |
| **Balance Sheet Assets** | `cash`, `receivables`, `inventory`, `ppe_net` | `cash_and_due_from_banks`, `fed_funds_and_repos`, `investment_securities (AFS/HTM)`, `loans_gross`, `allowance_for_loan_losses`, `loans_net`, `trading_assets` |
| **Balance Sheet Liabilities & Capital** | `accounts_payable`, `current_debt`, `long_term_debt`, `equity` | `deposits_non_interest`, `deposits_interest_bearing`, `short_term_borrowings`, `long_term_debt`, `common_equity`, `cet1_capital`, `tangible_common_equity (TCE)`, `risk_weighted_assets (RWA)` |

### 2.2 Banking Performance Metrics (Not Supported in `erp_core/performance.py`)
- **Net Interest Margin (NIM):** `NII / Average Earning Assets`
- **Efficiency / Cost-to-Income Ratio:** `Non-Interest Expense / Total Revenue`
- **Credit Quality & Coverage:** `NPL Ratio (Non-Performing Loans / Gross Loans)`, `NCO Ratio`, `Reserve Coverage (ACL / NPLs)`, `PCL / Average Loans`
- **Profitability & Capital Returns:** `ROA (Net Income / Average Assets)`, `ROE`, **`ROTCE` (Return on Tangible Common Equity = Net Income to Common / Average TCE)**
- **Regulatory Capital & Leverage:** `CET1 Ratio (CET1 / RWA)`, `Tier 1 Capital Ratio`, `Supplementary Leverage Ratio (SLR)`, `Loan-to-Deposit Ratio (LDR)`

### 2.3 Valuation Frameworks (Why `erp_core/dcf.py` Cannot Value Banks)
1. **FCFF / Enterprise Value DCF is invalid** because Enterprise Value cannot separate operating assets from financial liabilities.
2. **Required Equity-Side Valuation Engines (`erp_core/banking/valuation.py`):**
   - **Excess Return / Residual Income Model (Primary):**
     $$V_0 = \text{TCE}_0 + \sum_{t=1}^{T} \frac{(\text{ROE}_t - K_e) \times \text{BV}_{t-1}}{(1 + K_e)^t} + \frac{\text{TV}_{\text{RI}}}{(1 + K_e)^T}$$
     Directly links regulatory capital retention (`RWA` growth × target `CET1%`) to distributable dividends/buybacks.
   - **Dividend Discount Model (DDM):** Discounts sustainable dividends + buybacks constrained by `CET1 >= regulatory_minimum + management_buffer`.
   - **Justified Price-to-Tangible-Book (`P / TBV`):** $\frac{P}{\text{TBV}} = \frac{\text{ROTCE} - g}{K_e - g}$, benchmarked against JPM peer `ROTCE vs P/TBV` regression.

---

## 3. Recommended Target Architecture for a Future Banking Phase

To onboard JPMorgan Chase (`JPM`) and peers (`BAC`, `C`, `WFC`, `GS`, `MS`) cleanly without breaking Phases 1–6:
1. **New Subpackage:** `erp_core/banking/` (parallel to `erp_core/business_models/`, leaving industrial `erp_core/` untouched):
   - `banking/schema.py`: FDIC/FR Y-9C + SEC `us-gaap` bank XBRL tag contract (`InterestAndDividendIncomeOperating`, `InterestExpense`, `ProvisionForLoanLeaseAndOtherLosses`, `LoansAndLeasesReceivableNetReportedAmount`, `Deposits`, `CommonEquityTier1Capital`, `RiskWeightedAssets`).
   - `banking/performance.py`: NIM, Efficiency Ratio, ROTCE, NPL/ACL coverage, CET1/SLR.
   - `banking/forecast.py`: Balance-sheet-driven earning-asset & deposit-beta model, credit-cycle PCL model, and RWA/CET1 capital-constrained payout engine.
   - `banking/valuation.py`: Excess Return / Residual Income, Capital-Constrained DDM, and `P/TBV vs ROTCE` regression comps.
2. **Reused Existing Modules:** `erp_core/market_data.py`, `market_intel.py`, `event_study.py`, `macro.py` (especially yield-curve slope `DGS10 - DGS2`, credit spreads, and Fed Funds rate sensitivity!), and `dcf.wacc` (Cost of Equity $K_e$ only).
3. **Verdict:** **Feasible as a dedicated Phase 7/8 vertical** using `erp_core/banking/`, **not** compatible with the current industrial `erp_core/schema.py` or `dcf.py`.
