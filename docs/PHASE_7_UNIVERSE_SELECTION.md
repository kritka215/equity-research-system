# Phase 7 — US Non-Financial Universe Selection

**Universe Name:** US Non-Financial Forensic Universe (`config/forensic_universe.yaml`)  
**Inclusion Date:** `2026-12-04` | **Companies:** `37` | **Company-Years:** `263` (`FY2019–FY2026`)  

---

## 1. Sector Distribution (37 Companies Across 8 Non-Financial Sectors)
- **Technology & Software (8):** `MSFT`, `AAPL`, `GOOGL`, `META`, `ORCL`, `CRM`, `ADBE`, `CSCO`
- **Semiconductors (5):** `NVDA`, `AMD`, `INTC`, `QCOM`, `AVGO`
- **Consumer Discretionary & Retail (7):** `AMZN`, `TSLA`, `COST`, `WMT`, `HD`, `MCD`, `NKE`
- **Consumer Staples (3):** `KO`, `PEP`, `PG`
- **Healthcare (4):** `JNJ`, `MRK`, `PFE`, `ABT`
- **Industrials (5):** `CAT`, `HON`, `DE`, `FDX`, `UPS`
- **Energy & Materials (3):** `XOM`, `CVX`, `FCX`
- **Telecommunications (2):** `VZ`, `TMUS`

---

## 2. Exclusions & Survivorship Limitations
- **Banks Excluded (`JPM`):** Industrial Beneish, Sloan, and Altman formulations are invalid for banks; `JPM` remains isolated in `erp_core/banking/`.
- **Non-US Issuers Excluded (`ADS.DE`, `HINDUNILVR.NS`):** Phase 7 initial panel covers US SEC EDGAR `10-K` filers.
- **Survivorship Bias Caveat:** Because the 37-company universe is constructed from large/mid-cap companies listed as of `2026-12-04`, delisted or acquired historical firms are not included. This limitation is documented for any future Phase 9 backtesting.
- **XBRL Coverage Caveats:** Certain companies omit standardized XBRL tags (e.g., `META` lacks `InventoryNet`, while `HD` carries `InventoryNet = $25,817M` in FY2026; `DE` uses an unclassified balance sheet without `AssetsCurrent`/`LiabilitiesCurrent`). Missing items remain `NaN` (`missing_input`), never fabricated.
