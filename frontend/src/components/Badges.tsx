import React from "react";

export function EpistemicBadge({ label }: { label: string }) {
  const norm = (label || "").toUpperCase();
  let cls = "border-slate-300 bg-slate-100 text-slate-700";
  if (norm.includes("FACT")) {
    cls = "border-emerald-300 bg-emerald-50 text-emerald-800";
  } else if (norm.includes("GUIDANCE")) {
    cls = "border-cyan-300 bg-cyan-50 text-cyan-800";
  } else if (norm.includes("MODEL")) {
    cls = "border-blue-300 bg-blue-50 text-blue-800";
  } else if (norm.includes("JUDGMENT")) {
    cls = "border-amber-300 bg-amber-50 text-amber-800";
  }
  return (
    <span className={`inline-flex items-center rounded border px-1.5 py-0.5 text-[10px] font-semibold tracking-wide uppercase ${cls}`}>
      {label}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  const s = (status || "").toLowerCase();
  let cls = "border-slate-300 bg-slate-100 text-slate-700";
  if (s === "available_validated" || s === "pass" || s === "supporting" || s === "supported" || s === "reconciled") {
    cls = "border-emerald-300 bg-emerald-50 text-emerald-800";
  } else if (s === "available_with_caveats" || s === "exploratory" || s === "partially_supported" || s === "provisional") {
    cls = "border-amber-300 bg-amber-50 text-amber-800";
  } else if (s === "contradicting" || s === "contradicted" || s === "unattractive" || s === "not_supported" || s === "discrepancy") {
    cls = "border-rose-300 bg-rose-50 text-rose-800";
  } else if (s === "missing" || s === "not_applicable" || s === "unavailable") {
    cls = "border-slate-300 bg-slate-100 text-slate-500";
  }
  return (
    <span className={`inline-flex items-center rounded border px-2 py-0.5 text-[11px] font-medium ${cls}`}>
      {status.replaceAll("_", " ")}
    </span>
  );
}

export function ConclusionBadge({ conclusion }: { conclusion: string | null | undefined }) {
  const c = (conclusion || "Unknown").toLowerCase();
  let cls = "border-slate-300 bg-slate-100 text-slate-800";
  if (c === "attractive") cls = "border-emerald-300 bg-emerald-50 text-emerald-800";
  else if (c.includes("potentially attractive")) cls = "border-teal-300 bg-teal-50 text-teal-800";
  else if (c === "fairly valued") cls = "border-blue-300 bg-blue-50 text-blue-800";
  else if (c === "unattractive") cls = "border-rose-300 bg-rose-50 text-rose-800";
  else if (c.includes("insufficient")) cls = "border-amber-300 bg-amber-50 text-amber-800";

  return (
    <span className={`inline-flex items-center rounded border px-2.5 py-1 text-xs font-semibold ${cls}`}>
      {conclusion || "Not Generated"}
    </span>
  );
}
