"use client";

import React, { useMemo, useState } from "react";
import { ArrowDown, ArrowUp, Search } from "lucide-react";

export interface ColumnDef<T> {
  key: string;
  label: string;
  align?: "left" | "right";
  render?: (row: T) => React.ReactNode;
}

export function DataTable<T extends Record<string, unknown>>({
  rows,
  columns,
  searchable = false,
  emptyMessage = "No records available.",
  maxRows,
}: {
  rows: T[];
  columns: ColumnDef<T>[];
  searchable?: boolean;
  emptyMessage?: string;
  maxRows?: number;
}) {
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<string | null>(null);
  const [sortAsc, setSortAsc] = useState(true);

  const filtered = useMemo(() => {
    let out = rows || [];
    if (searchable && query.trim()) {
      const q = query.toLowerCase();
      out = out.filter((r) =>
        columns.some((c) => String(r[c.key] ?? "").toLowerCase().includes(q))
      );
    }
    if (sortKey) {
      out = [...out].sort((a, b) => {
        const av = a[sortKey];
        const bv = b[sortKey];
        if (av === null || av === undefined) return 1;
        if (bv === null || bv === undefined) return -1;
        const an = Number(av);
        const bn = Number(bv);
        if (Number.isFinite(an) && Number.isFinite(bn)) {
          return sortAsc ? an - bn : bn - an;
        }
        return sortAsc
          ? String(av).localeCompare(String(bv))
          : String(bv).localeCompare(String(av));
      });
    }
    return maxRows ? out.slice(0, maxRows) : out;
  }, [rows, columns, searchable, query, sortKey, sortAsc, maxRows]);

  if (!rows || rows.length === 0) {
    return (
      <div className="rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)] p-4 text-xs text-[var(--text-muted)]">
        {emptyMessage}
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {searchable && (
        <div className="relative max-w-xs">
          <Search className="pointer-events-none absolute left-2.5 top-2 h-3.5 w-3.5 text-[var(--text-muted)]" />
          <input
            type="text"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Filter rows..."
            className="w-full rounded border border-[var(--border-subtle)] bg-[var(--bg-elevated)] py-1.5 pl-8 pr-3 text-xs text-[var(--text-primary)] outline-none focus:border-[var(--accent-blue)]"
          />
        </div>
      )}
      <div className="overflow-x-auto rounded border border-[var(--border-subtle)] bg-[var(--bg-panel)]">
        <table className="w-full border-collapse text-left text-xs">
          <thead>
            <tr className="border-b border-[var(--border-subtle)] bg-[var(--bg-elevated)] text-[11px] uppercase tracking-wider text-[var(--text-secondary)]">
              {columns.map((col) => (
                <th
                  key={col.key}
                  onClick={() => {
                    if (sortKey === col.key) setSortAsc(!sortAsc);
                    else {
                      setSortKey(col.key);
                      setSortAsc(true);
                    }
                  }}
                  className={`cursor-pointer select-none whitespace-nowrap px-3 py-2 font-semibold hover:text-[var(--text-primary)] ${
                    col.align === "right" ? "text-right" : "text-left"
                  }`}
                >
                  <span className="inline-flex items-center gap-1">
                    {col.label}
                    {sortKey === col.key &&
                      (sortAsc ? <ArrowUp className="h-3 w-3" /> : <ArrowDown className="h-3 w-3" />)}
                  </span>
                </th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-[var(--border-subtle)]">
            {filtered.map((row, idx) => (
              <tr key={idx} className="hover:bg-[var(--bg-elevated)]/60">
                {columns.map((col) => (
                  <td
                    key={col.key}
                    className={`px-3 py-2 tabular-nums ${
                      col.align === "right" ? "text-right" : "text-left"
                    }`}
                  >
                    {col.render ? col.render(row) : String(row[col.key] ?? "N/A")}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
