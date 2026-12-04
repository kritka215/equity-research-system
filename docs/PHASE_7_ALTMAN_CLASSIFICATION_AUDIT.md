# Phase 7 — Altman Formulation Classification Audit

**Audit Date:** 2026-12-04  
**Scope:** Independent review of `altman_type` across all 37 universe companies in `config/forensic_universe.yaml` (plus bank exclusion `JPM`).

---

## 1. Specific Case Reviews (`MSFT`, `AAPL`, `FCX`)
- **`MSFT` (`Z''` Non-Manufacturing) — CONFIRMED APPROPRIATE:** Asset-light software/cloud model; `Z''` removes asset turnover (`X5`) and uses book equity / total liabilities (`Z'' = 4.4853` in FY2025, `safe`).
- **`AAPL` (`Z` Public Manufacturing) — QUESTIONABLE (`D7-02`, MEDIUM):** Apple sells physical devices, **but outsources 100% of assembly** (Foxconn/Pegatron) and generates high-margin Services revenue with minimal PP&E (`$49.8B` on `$359.2B` assets) and negative retained earnings (`-$14.3B` from buybacks). Under `Z`, `X4` (`MktCap / Total_Liab = 13.22x`) dominates (`Z = 10.1971`). `Z''` (non-manufacturing / outsourced brand) is arguably more appropriate conceptually.
- **`FCX` (`Z` Public Manufacturing) — ACCEPTABLE WITH CAVEAT:** Freeport-McMoRan is an extractive mining/smelting producer with heavy PP&E (`$38.5B` / `70%` of assets), closer to industrial manufacturing asset intensity than services (`Z = 2.3046` in FY2024, `grey`), though commodity-price cyclicality is a limitation.

---

## 2. Full 37-Company Classification Audit Table

| Sector | Tickers | Assigned `altman_type` | Audit Assessment |
|---|---|---|---|
| **Technology & Software** | `MSFT`, `GOOGL`, `META`, `ORCL`, `CRM`, `ADBE` | `non_manufacturing` (`Z''`) | **Appropriate** (software/cloud/ads) |
| **Technology & Software** | `AAPL`, `CSCO` | `public_manufacturing` (`Z`) | **Questionable (`D7-02`, MEDIUM):** Outsourced assembly + high software/services mix; `Z''` recommended |
| **Semiconductors** | `INTC` | `public_manufacturing` (`Z`) | **Appropriate** (integrated fab manufacturer) |
| **Semiconductors** | `NVDA`, `AMD`, `QCOM`, `AVGO` | `public_manufacturing` (`Z`) | **Questionable (`D7-02`, LOW/MEDIUM):** Fabless semiconductor designers (TSMC manufactures wafers); `Z''` or dual `Z/Z''` reporting recommended; `NVDA` pre-2024 `X4` also affected by split-adjusted price mismatch (`D7-03`) |
| **Consumer Disc. & Retail** | `AMZN`, `COST`, `WMT`, `HD`, `MCD` | `non_manufacturing` (`Z''`) | **Appropriate** (retail/restaurants) |
| **Consumer Disc. & Retail** | `TSLA` | `public_manufacturing` (`Z`) | **Appropriate** (vertically integrated auto manufacturing) |
| **Consumer Disc. & Retail** | `NKE` | `public_manufacturing` (`Z`) | **Questionable (`D7-02`, MEDIUM):** 100% outsourced footwear/apparel contract manufacturing; `Z''` recommended |
| **Consumer Staples** | `KO`, `PEP`, `PG` | `public_manufacturing` (`Z`) | **Appropriate** (`KO` concentrate/bottling hybrid noted) |
| **Healthcare** | `JNJ`, `MRK`, `PFE`, `ABT` | `public_manufacturing` (`Z`) | **Appropriate** (pharma/medtech manufacturing; note `JNJ`/`MRK`/`PFE` lack `OperatingIncomeLoss` tag in CompanyFacts -> `0` Altman obs) |
| **Industrials** | `CAT`, `HON`, `DE` | `public_manufacturing` (`Z`) | **Appropriate** (`DE` lacks classified CA/CL -> `0` Altman obs) |
| **Industrials** | `FDX`, `UPS` | `non_manufacturing` (`Z''`) | **Appropriate** (logistics/parcel) |
| **Energy & Materials** | `XOM`, `CVX`, `FCX` | `public_manufacturing` (`Z`) | **Acceptable** (capital-intensive upstream/refining/mining; `XOM`/`CVX` lack `OperatingIncomeLoss` tag -> `0` Altman obs) |
| **Telecommunications** | `VZ`, `TMUS` | `non_manufacturing` (`Z''`) | **Appropriate** (`VZ` lacks `OperatingIncomeLoss` -> `0` obs) |
| **Banking (Excluded)** | `JPM` | Excluded (`not_applicable`) | **Confirmed Correct** (handled in `erp_core/banking/`) |
