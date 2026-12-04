# Phase 7 — Manual Validation of Three Company-Year Observations

**Date:** 2026-12-04  
**Methodology:** Independent calculation from raw point-in-time SEC CompanyFacts inputs (`raw_canonical_panel.csv`) compared against automated outputs (`beneish_scores.csv`, `sloan_accruals.csv`, `piotroski_scores.csv`, `altman_scores.csv`, `reality_check_flags.csv`).

---

## Observation 1: Microsoft Corporation (`MSFT`) — FY2025 (`Technology & Software`, `Z''` Non-Manufacturing)

### Raw Inputs ($M)
- **FY2024:** `Rev = 245,122`, `GP = 171,008`, `SGA = 7,609`, `EBIT = 109,433`, `NI_cont = 88,136`, `DA = 15,200`, `CFO = 118,548`, `AR = 56,924`, `CA = 159,734`, `PPE = 135,591`, `TA = 512,163`, `CL = 125,286`, `STD = 2,249`, `LTD = 42,688`, `TL = 243,686`, `RE = 173,144`, `Eq = 268,477`, `Shares_basic = 7,431`.
- **FY2025:** `Rev = 281,724`, `GP = 193,893`, `SGA = 7,223`, `EBIT = 128,528`, `NI_cont = 101,832`, `DA = 22,000`, `CFO = 136,162`, `AR = 69,905`, `CA = 191,131`, `PPE = 204,966`, `TA = 619,003`, `CL = 141,218`, `STD = 2,999`, `LTD = 40,152`, `TL = 275,524`, `RE = 237,731`, `Eq = 343,479`, `Shares_basic = 7,433`.

### Component Reconciliation
| Metric | Formula | Manual Calc | Automated | Diff | Status |
|---|---|---:|---:|---:|---|
| **DSRI** | `(69905/281724)/(56924/245122)` | `1.0685` | `1.0685` | `0.0000` | PASS |
| **GMI** | `(171008/245122)/(193893/281724)` | `1.0137` | `1.0137` | `0.0000` | PASS |
| **AQI** | `(1-396097/619003)/(1-295325/512163)` | `0.8506` | `0.8506` | `0.0000` | PASS |
| **SGI** | `281724/245122` | `1.1493` | `1.1493` | `0.0000` | PASS |
| **DEPI** | `(15200/150791)/(22000/226966)` | `1.0399` | `1.0399` | `0.0000` | PASS |
| **SGAI** | `(7223/281724)/(7609/245122)` | `0.8259` | `0.8259` | `0.0000` | PASS |
| **TATA** | `(101832-136162)/619003` | `-0.0555` | `-0.0555` | `0.0000` | PASS |
| **LVGI** | `(43151/619003)/(44937/512163)` | `0.7945` | `0.7945` | `0.0000` | PASS |
| **Beneish M** | Weighted sum | **`-2.4947`** | **`-2.4947`** | `0.0000` | PASS |
| **Sloan Accrual** | `(101832-136162)/565583` | **`-0.0607`** | **`-0.0607`** | `0.0000` | PASS |
| **Cash Conv.** | `136162/101832` | **`1.3371`** | **`1.3371`** | `0.0000` | PASS |
| **Piotroski F** | `F1=1,F2=1,F3=0,F4=1,F5=1,F6=1,F7=0,F8=0,F9=0` | **`5`** | **`5.0`** | `0` | PASS |
| **Altman `Z''`** | `6.56(0.0806)+3.26(0.3841)+6.72(0.2076)+1.05(1.2466)` | **`4.4853`** | **`4.4853`** | `0.0000` | PASS |

---

## Observation 2: Apple Inc. (`AAPL`) — FY2025 (`Technology / Hardware`, `Z` Public Manufacturing)

### Raw Inputs ($M)
- **FY2024:** `Rev = 391,035`, `GP = 180,683`, `SGA = 26,097`, `EBIT = 123,216`, `NI_cont = 93,736`, `DA = 11,445`, `CFO = 118,254`, `AR = 33,410`, `CA = 152,987`, `PPE = 45,680`, `TA = 364,980`, `CL = 176,392`, `STD = 10,912`, `LTD = 85,750`, `TL = 308,030`, `RE = -19,154`, `MktCap = 3,443,452.58`.
- **FY2025:** `Rev = 416,161`, `GP = 195,201`, `SGA = 27,601`, `EBIT = 133,050`, `NI_cont = 112,010`, `DA = 11,698`, `CFO = 111,482`, `AR = 39,777`, `CA = 147,957`, `PPE = 49,834`, `TA = 359,241`, `CL = 165,631`, `STD = 12,350`, `LTD = 78,328`, `TL = 285,508`, `RE = -14,264`, `MktCap = 3,773,977.10`.

### Component Reconciliation
| Metric | Formula | Manual Calc | Automated | Diff | Status |
|---|---|---:|---:|---:|---|
| **Beneish M** | `DSRI=1.1187, GMI=0.9851, AQI=0.9863, SGI=1.0643, DEPI=1.0539, SGAI=0.9938, TATA=0.0015, LVGI=0.9531` | **`-2.2974`** | **`-2.2974`** | `0.0000` | PASS |
| **Sloan Accrual** | `(112010-111482)/362110.5` | **`+0.0015`** | **`0.0015`** | `0.0000` | PASS |
| **Cash Conv.** | `111482/112010` | **`0.9953`** | **`0.9953`** | `0.0000` | PASS |
| **Altman `Z`** | `1.2(-0.0492)+1.4(-0.0397)+3.3(0.3704)+0.6(13.2185)+1.0(1.1584)` | **`10.1971`** | **`10.1971`** | `0.0000` | PASS |
| **Reality Check (`RC-A1`)** | `AR_growth (19.06%) - Rev_growth (6.43%)` | **`+0.1263`** | **`0.1263`** | `0.0000` | PASS (`MEDIUM`) |

---

## Observation 3: Freeport-McMoRan Inc. (`FCX`) — FY2024 (`Energy & Materials`, `Z` Public Manufacturing)

### Raw Inputs ($M)
- **FY2023:** `Rev = 22,703`, `GP = 7,008`, `SGA = 479`, `EBIT = 6,225`, `NI_cont = 3,751`, `DA = 2,068`, `CFO = 5,279`, `AR = 1,209`, `CA = 14,065`, `PPE = 35,295`, `TA = 52,506`, `CL = 5,815`, `STD = 766`, `LTD = 8,656`, `TL = 25,196`, `RE = -2,059`, `MktCap = 61,428.51`, `Shares = 1,434`.
- **FY2024:** `Rev = 25,169`, `GP = 7,374`, `SGA = 513`, `EBIT = 6,864`, `NI_cont = 4,399`, `DA = 2,241`, `CFO = 7,160`, `AR = 578`, `CA = 13,296`, `PPE = 38,514`, `TA = 54,848`, `CL = 5,496`, `STD = 41`, `LTD = 8,907`, `TL = 26,070`, `RE = -170`, `MktCap = 55,025.60`, `Shares = 1,438`.

### Component Reconciliation
| Metric | Formula | Manual Calc | Automated | Diff | Status |
|---|---|---:|---:|---:|---|
| **Beneish M** | `DSRI=0.4312, GMI=1.0536, AQI=0.9244, SGI=1.1086, DEPI=1.0066, SGAI=0.9660, TATA=-0.0503, LVGI=0.9091` | **`-3.1078`** | **`-3.1078`** | `0.0000` | PASS |
| **Sloan Accrual** | `(4399-7160)/53677` | **`-0.0514`** | **`-0.0514`** | `0.0000` | PASS |
| **Cash Conv.** | `7160/4399` | **`1.6276`** | **`1.6276`** | `0.0000` | PASS |
| **Piotroski F** | `F1=1,F2=1,F3=1,F4=1,F5=1,F6=1,F7=0,F8=0,F9=1` | **`7`** | **`7.0`** | `0` | PASS |
| **Altman `Z`** | `1.2(0.1422)+1.4(-0.0031)+3.3(0.1251)+0.6(2.1107)+1.0(0.4589)` | **`2.3046`** | **`2.3046`** | `0.0000` | PASS (`grey`) |

**Result:** Zero unexplained discrepancies (`0.0000` across all components).
