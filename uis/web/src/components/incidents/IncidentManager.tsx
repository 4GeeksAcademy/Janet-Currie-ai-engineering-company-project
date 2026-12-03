"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { toUserMessage } from "@/lib/apiClient";
import {
  BRANCHES,
  CATEGORIES,
  ORIGINS,
  STATUSES,
  changeIncidentStatus,
  labelFor,
  listIncidents,
  loadSummary,
  nextStatuses,
  type Incident,
  type IncidentSummary,
} from "@/lib/incidentManager";

const emptyFilters = { status: "", origin: "", branch: "", category: "" };

export function IncidentManager() {
  const [filters, setFilters] = useState(emptyFilters);
  const [rows, setRows] = useState<Incident[]>([]);
  const [summary, setSummary] = useState<IncidentSummary | null>(null);
  const [listState, setListState] = useState<"loading" | "ready" | "error">("loading");
  const [summaryState, setSummaryState] = useState<"loading" | "ready" | "error">("loading");
  const [listError, setListError] = useState("");
  const [summaryError, setSummaryError] = useState("");
  const [rowError, setRowError] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);

  const refreshList = async (active: Record<string, string>, signal?: AbortSignal) => {
    setListState("loading");
    setListError("");
    try {
      const next = await listIncidents(active, signal);
      if (signal?.aborted) return;
      setRows(next);
      setListState("ready");
    } catch (err) {
      if (signal?.aborted) return;
      setListState("error");
      setListError(toUserMessage(err));
    }
  };

  const refreshSummary = async (signal?: AbortSignal) => {
    setSummaryState("loading");
    setSummaryError("");
    try {
      const next = await loadSummary(signal);
      if (signal?.aborted) return;
      setSummary(next);
      setSummaryState("ready");
    } catch (err) {
      if (signal?.aborted) return;
      setSummaryState("error");
      setSummaryError(toUserMessage(err));
    }
  };

  useEffect(() => {
    const controller = new AbortController();
    void refreshList(filters, controller.signal);
    return () => controller.abort();
  }, [filters]);

  useEffect(() => {
    const controller = new AbortController();
    void refreshSummary(controller.signal);
    return () => controller.abort();
  }, []);

  const onStatus = async (row: Incident, status: string) => {
    if (busyId) return;
    const previous = rows;
    setBusyId(row.id);
    setRowError((current) => ({ ...current, [row.id]: "" }));
    setRows((current) => current.map((item) => (item.id === row.id ? { ...item, status } : item)));
    try {
      const updated = await changeIncidentStatus(row.id, status);
      setRows((current) => {
        const replaced = current.map((item) => (item.id === updated.id ? updated : item));
        return filters.status && updated.status !== filters.status
          ? replaced.filter((item) => item.id !== updated.id)
          : replaced;
      });
      await refreshSummary();
    } catch (err) {
      setRows(previous);
      setRowError((current) => ({ ...current, [row.id]: toUserMessage(err) }));
    } finally {
      setBusyId(null);
    }
  };

  const filtered = Boolean(filters.status || filters.origin || filters.branch || filters.category);

  return (
    <div className="space-y-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-2xl font-semibold text-slate-900">Incidents</h2>
        <Link href="/incidents/new" className="rounded-md bg-sky-700 px-4 py-2 text-sm font-semibold text-white">Register an incident</Link>
      </div>
      <section aria-label="All incident totals" className="rounded-xl border border-slate-200 bg-white p-4">
        <h3 className="font-semibold text-slate-900">Summary for every incident</h3>
        {filtered ? <p className="mt-1 text-sm text-slate-600">These totals ignore the list filters.</p> : null}
        {summaryState === "loading" ? <p role="status">Loading summary…</p> : null}
        {summaryState === "error" ? (
          <div role="alert">
            <p>{summaryError}</p>
            <button type="button" className="mt-2 underline" onClick={() => void refreshSummary()}>Try again</button>
          </div>
        ) : null}
        {summaryState === "ready" && summary ? <SummaryView summary={summary} /> : null}
      </section>
      <form className="grid gap-3 md:grid-cols-4" onSubmit={(event) => event.preventDefault()}>
        <Filter label="Status" value={filters.status} options={STATUSES} onChange={(status) => setFilters({ ...filters, status })} />
        <Filter label="Origin" value={filters.origin} options={ORIGINS} onChange={(origin) => setFilters({ ...filters, origin })} />
        <Filter label="Branch" value={filters.branch} options={BRANCHES} onChange={(branch) => setFilters({ ...filters, branch })} />
        <Filter label="Category" value={filters.category} options={CATEGORIES} onChange={(category) => setFilters({ ...filters, category })} />
        <button type="button" className="text-sm font-semibold text-sky-800 underline" onClick={() => setFilters(emptyFilters)}>Clear filters</button>
      </form>
      {listState === "loading" ? <p role="status">Loading incidents…</p> : null}
      {listState === "error" ? (
        <div role="alert">
          <p>{listError}</p>
          <button type="button" className="mt-2 underline" onClick={() => void refreshList(filters)}>Try again</button>
        </div>
      ) : null}
      {listState === "ready" && rows.length === 0 ? (
        <p>{filtered ? "No incidents match these filters." : "No incidents have been registered."}</p>
      ) : null}
      {listState === "ready" ? (
        <ul className="space-y-3">
          {rows.map((row) => (
            <li key={row.id} className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="font-semibold text-slate-900">{row.title}</p>
              <p className="mt-1 text-sm text-slate-600">
                {labelFor(CATEGORIES, row.category)} · {labelFor(STATUSES, row.status)} · {labelFor(ORIGINS, row.origin)} · {labelFor(BRANCHES, row.branch)} · {row.created_at.slice(0, 10)}
              </p>
              {nextStatuses(row.status).length === 0 ? <p className="mt-2 text-sm font-semibold">No further status change.</p> : (
                <div className="mt-3 flex flex-wrap gap-2">
                  {nextStatuses(row.status).map((status) => (
                    <button key={status} type="button" disabled={busyId === row.id} onClick={() => void onStatus(row, status)} className="rounded-md border border-sky-700 px-3 py-1 text-sm font-semibold text-sky-800 disabled:opacity-60">
                      Mark {labelFor(STATUSES, status)}
                    </button>
                  ))}
                </div>
              )}
              {rowError[row.id] ? <p role="alert" className="mt-2 text-sm text-rose-800">{rowError[row.id]}</p> : null}
            </li>
          ))}
        </ul>
      ) : null}
      <p className="text-sm"><Link className="underline" href="/incidents/legacy">Open the legacy CSV analysis</Link></p>
    </div>
  );
}

function Filter({ label, value, options, onChange }: { label: string; value: string; options: readonly (readonly [string, string])[]; onChange: (value: string) => void }) {
  return (
    <label className="text-sm font-semibold text-slate-900">
      {label}
      <select aria-label={label} value={value} onChange={(event) => onChange(event.target.value)} className="mt-1 w-full rounded-md border border-slate-300 px-2 py-2 font-normal">
        <option value="">Any</option>
        {options.map(([option, text]) => <option key={option} value={option}>{text}</option>)}
      </select>
    </label>
  );
}

function SummaryView({ summary }: { summary: IncidentSummary }) {
  return (
    <div className="mt-3 grid gap-4 md:grid-cols-2">
      <p className="font-semibold">Total {summary.total}</p>
      <CountList title="Status" pairs={STATUSES} counts={summary.by_status} />
      <CountList title="Category" pairs={CATEGORIES} counts={summary.by_category} />
      <CountList title="Origin" pairs={ORIGINS} counts={summary.by_origin} />
      <CountList title="Branch" pairs={BRANCHES} counts={summary.by_branch} />
    </div>
  );
}

function CountList({ title, pairs, counts }: { title: string; pairs: readonly (readonly [string, string])[]; counts: Record<string, number> }) {
  return (
    <div>
      <h4 className="font-semibold">{title}</h4>
      <ul className="mt-1 text-sm">
        {pairs.map(([value, label]) => <li key={value}>{label}: {counts[value] ?? 0}</li>)}
      </ul>
    </div>
  );
}
