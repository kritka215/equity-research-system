# CROSS-COMPANY VALIDATION REPORT: NIKE (NKE) vs ADIDAS (ADS.DE)

**As-Of Date:** 2026-11-20 | **Purpose:** Phase 5 Multi-Company Portability Proof

Both companies were executed independently through the shared `erp_core` engines using separate YAML configs (`config/NKE.yaml`, `config/ADS.yaml`) and isolated output directories (`data/processed/nke/`, `data/processed/ads/`).

| Metric | Nike (NKE) | Adidas (ADS.DE) | Comparability Note |
|---|---|---|---|
| Accounting Standard | us_gaap | ifrs_16 | US GAAP expenses operating rent in EBIT; IFRS 16 capitalizes leases |
| Reporting Currency | USD | EUR | Local currency preserved; DCF & WACC matched to local currency |
| Fiscal Year-End (FY2025) | 2025-05-31 | 2025-12-31 | 7-month asynchronous fiscal calendar offset |
| FY2025 Revenue Growth | -0.0984 | 0.0476 | Comparable YoY local-currency growth |
| FY2025 Gross Margin | 0.4273 | 0.5161 | Directly comparable |
| FY2025 EBIT Margin | 0.0799 | 0.0829 | IFRS 16 excludes lease interest from EBIT (~small lift vs GAAP) |
| FY2025 EBITDA Margin (Reported) | 0.0967 | 0.128 | NOT directly comparable (IFRS 16 adds back ROU depreciation) |
| FY2025 Net Margin | 0.0695 | 0.054 | Comparable bottom-line margin |
| FY2025 ROIC | 0.258 | 0.1691 | ADS includes capitalized leases in invested capital |
| FY2025 ROE | 0.2329 | 0.2382 | Comparable |
| FY2025 DIO (Days) | 103.1 | 177.3 | Comparable inventory efficiency metric |
| FY2025 DSO (Days) | 37.2 | 38.8 | Comparable |
| FY2025 DPO (Days) | 47.9 | 88.5 | Comparable |
| FY2025 Cash Conversion Cycle (Days) | 92.4 | 127.6 | Comparable |
| FY2025 Financial Debt (ex-Leases) | $7,961.0M | €2,643.0M | Pure financial debt excluding lease liabilities |
| FY2025 Lease Liabilities | $3,052.0M | €2,913.0M | NKE ASC 842 operating leases; ADS IFRS 16 (€603M current + €2,310M non-current) |
| FY2025 Total Debt (incl. Leases) | $11,013.0M (harmonized) | €5,556.0M (reported) | Harmonized total debt including lease obligations |
| FY2025 Net Debt (Reported Basis) | $-1,190.0M | €4,036.0M | NKE excludes ASC 842 leases; ADS includes €2,913M IFRS 16 leases (net of €1,520M cash+STI) |
| FY2025 Net Debt (incl. Leases, Harmonized) | $1,862.0M | €4,036.0M | Both companies include lease liabilities net of cash+STI |
| FY2025 Net Debt / EBITDA (Reported) | -0.27 | 1.27 | NOT directly comparable (ADS includes leases in debt & ROU D&A in EBITDA) |
| FY2025 Net Debt (incl. Leases) / Reported EBITDA | 0.42 | 1.27 | Harmonized numerator (incl. leases); EBITDA denominator still reflects GAAP vs IFRS 16 |
| FY2025 Financial Net Debt (ex-Leases) / Reported EBITDA | -0.27 | 0.35 | Ex-lease net debt (€1,123M for ADS); ADS EBITDA still includes ROU D&A add-back |
| FY2025 CapEx / D&A | 0.5548 | 0.4255 | NOT directly comparable (ADS D&A includes IFRS 16 ROU depreciation) |
| FY2025 FCF Margin (Reported) | 0.0706 | 0.011 | NOT directly comparable (ADS IFRS 16 places €220M interest paid & lease principal in CFF) |
| FY2025 FCF Margin (Interest-Paid-Adjusted Proxy) | 0.0706 | 0.0022 | Deducts €220M Interest Paid Cff from ADS CFO (€54M adj. FCF); lease principal in CFF (-€500M total debt repaid) still excluded |
| WACC (Local Currency) | 0.0878 | 0.0804 | NKE USD (Rf 5.04%); ADS EUR (Bund 3.42%) |
| Base DCF Implied Value / Share | $44.33 | €301.46 (PROVISIONAL unadjusted) / €231.62 (PROVISIONAL Method A diag.) | Local currency per share; ADS DCF is PROVISIONAL pending Annual Report Lease Note disclosures |
| Market Price (as_of 2026-11-20) | $33.47 | €165.00 | NYSE (USD) vs XETRA (EUR) |
| 2014-2026 Ann. Volatility | 0.3076 | 0.3176 | Comparable |
| 2014-2026 Max Drawdown | -0.7967 | -0.7154 | Comparable |