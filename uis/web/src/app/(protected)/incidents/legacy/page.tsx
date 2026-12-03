"use client";

import dynamic from "next/dynamic";

const IncidentAnalyzer = dynamic(
  () =>
    import("@/components/IncidentAnalyzer").then((mod) => ({
      default: mod.IncidentAnalyzer,
    })),
  {
    loading: () => (
      <p className="rounded-xl border border-slate-200 bg-white p-6 text-sm text-slate-600" role="status">
        Loading legacy incident analysis…
      </p>
    ),
  },
);

export default function LegacyIncidentsPage() {
  return (
    <div className="space-y-4">
      <p className="rounded-md border border-amber-300 bg-amber-50 p-3 text-sm text-amber-950">
        Legacy CSV analysis. Uploading a file here does not create or change saved incidents.
      </p>
      <IncidentAnalyzer />
    </div>
  );
}
