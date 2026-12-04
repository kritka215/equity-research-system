# Phase 6 — Cross-Industry Validation (`NKE` vs `ADS.DE` vs `MSFT` vs `HINDUNILVR.NS`)

**As-Of Date:** 2026-11-20 | **Audit Date:** 2026-12-04  
**Outputs:** [cross_industry_comparison.csv](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/cross_industry/cross_industry_comparison.csv), [cross_industry_validation_report.md](file:///c:/Users/GUDIA/Downloads/equity-research-system/data/processed/cross_industry/cross_industry_validation_report.md)

---

## 1. Cross-Industry Comparison Summary

| Dimension | Nike (`NKE`) | Adidas (`ADS.DE`) | Microsoft (`MSFT`) | HUL (`HINDUNILVR.NS`) | Comparability Caveat |
|---|---|---|---|---|---|
| **Business Model** | Apparel & Footwear | Apparel & Footwear | Technology & Cloud | Consumer Staples / FMCG | 3 distinct archetypes |
| **Accounting** | US GAAP (`ASC 842`) | `IFRS 16` | US GAAP (`ASC 842`) | `Ind AS 116` | Leases capitalized in IFRS/Ind AS |
| **Currency / FYE** | USD / May 31 (`FY25`) | EUR / Dec 31 (`FY25`) | USD / Jun 30 (`FY26`) | INR / Mar 31 (`FY26`) | Up to 13-month asynchronous offset |
| **Gross Margin** | 42.73% | 51.61% | 67.94% | 48.50% | Software vs Apparel vs FMCG |
| **EBIT Margin** | 7.99% | 8.29% | 46.78% | 21.52% | IFRS/Ind AS exclude lease interest |
| **EBITDA Margin** | 9.67% | 12.80% | 58.53% | 23.77% | **NOT comparable** (ROU D&A) |
| **DIO / CCC (Days)** | 103.1d / 92.4d | 177.3d / 127.6d | 4.8d / -51.8d | 53.2d / -75.5d | Negative CCC in MSFT & HUL |
| **CapEx / Revenue** | 0.93% | 1.92% | 34.94% | 2.13% | MSFT AI/cloud datacenter CapEx |
| **FCF Margin (Rep.)** | 7.06% | 1.10% | 20.19% | 15.12% | **NOT comparable** (CFF interest/leases; SBC) |
| **WACC (Local)** | 8.78% | 8.04% | 9.14% | 12.32% | Local Rf (`5.04%` / `3.42%` / `4.92%` / `7.38%`) |
| **Base Gordon DCF** | `$44.33` | `€301.46` (PROV) / `€231.62` (Diag) | `$371.02` (`$333.44` ex-SBC) | `₹946.80` (PROV) | ADS & HUL DCF marked PROVISIONAL |

---

## 2. Key Non-Comparability Explanations
1. **Asynchronous Fiscal Calendars:** `NKE` (`May 31`), `ADS.DE` (`Dec 31`), `HINDUNILVR.NS` (`Mar 31`), and `MSFT` (`Jun 30`) span different macro quarters.
2. **Lease Accounting (`US GAAP` vs `IFRS 16` / `Ind AS 116`):** IFRS 16 and Ind AS 116 boost reported EBITDA via ROU D&A add-back and shift interest paid / lease principal into CFF.
3. **Intangible & R&D Accounting:** `MSFT` expenses `$35.6B` R&D (`10.72%` of revenue) under US GAAP (`30.83%` GAAP ROIC vs `26.71%` R&D-adjusted ROIC), whereas `HUL` carries `₹492.5B` of goodwill & intangibles (`61.7%` of total assets) on its Ind AS balance sheet.
4. **SBC Economics:** `MSFT` SBC (`$12.4B`, `3.74%` of revenue) reduces FCF margin from `20.19%` to `16.45%` (`$371.02/sh` → `$333.44/sh`).
