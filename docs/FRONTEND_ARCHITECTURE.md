# Frontend Architecture

## 1. Technology Stack & Rationale
- **Next.js 15 (App Router) + React 19 + TypeScript:** File-system routing (`/`, `/company/[ticker]`), strict compile-time typing against backend JSON/CSV contracts, and built-in `/api/*` rewrite proxy to `http://127.0.0.1:8000`.
- **Tailwind CSS v4:** Utility-first dark/light institutional terminal theme (`globals.css` CSS variables, tabular numerals `.tabular-nums`, `@media print` rules).
- **Recharts + Lucide React:** Responsive SVG charts for financials, forecasts, and scenario valuations; crisp 14px–16px UI icons.
- **Vitest:** Fast TypeScript unit testing (`npm test`).

## 2. Directory Layout (`frontend/`)
```text
frontend/
  next.config.ts               # Rewrites /api/* -> NEXT_PUBLIC_API_BASE (default http://127.0.0.1:8000)
  package.json                 # Next 15.1.6, React 19, Recharts 2.15, Tailwind 4, Vitest 3
  src/
    app/
      globals.css              # Dark/light CSS variables, tabular-nums, print styles
      layout.tsx               # Root layout
      page.tsx                 # Home / Research Terminal (search + 5 primary cases + 40-company directory)
      company/[ticker]/page.tsx# Persistent header + 11-tab workspace router
    components/
      Badges.tsx               # EpistemicBadge, StatusBadge, ConclusionBadge
      CompanyHeader.tsx        # Persistent company header, Re-run trigger, Theme toggle, Provisional banner
      DataTable.tsx            # Sortable, filterable dense financial table
      SidebarNav.tsx           # 11-tab navigation + quick ticker switcher
      views/
        OverviewAndFinancialsViews.tsx
        ValuationIndustryMacroViews.tsx
        ForensicsFilingsQuantViews.tsx
        ThesisAndReportViews.tsx
    lib/
      api.ts                   # Typed REST client
      format.ts                # Currency ($, ₹, €, £), millions, %, null-safe N/A formatters
      types.ts                 # TypeScript contracts matching Phases 1-10
    __tests__/
      format.test.ts           # Vitest unit tests
```
