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
  const [listState, setListState] = useState<"loading" | "ready" | "error">("ready");
  const [summaryState, setSummaryState] = useState<"loading" | "ready" | "error">("loading");
  const [listError, setListError] = useState("");
  const [summaryError, setSummaryError] = useState("");
  const [rowError, setRowError] = useState<Record<string, string>>({});
  const [busyId, setBusyId] = useState<string | null>(null);
  const [openId, setOpenId] = useState<string | null>(null);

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
    const chosen = Boolean(filters.status || filters.origin || filters.branch || filters.category);
    if (!chosen) {
      setRows([]);
      setListError("");
      setListState("ready");
      return;
    }
    const controller = new AbortController();
    void refreshList(filters, controller.signal);
    return () => controller.abort();
  }, [filters]);

  useEffect(() => {
    const controller = new AbortController();
    void refreshSummary(controller.signal);
    return () => controller.abort();
  }, []);

  const applyFilters = (next: typeof emptyFilters) => {
    const chosen = Boolean(next.status || next.origin || next.branch || next.category);
    if (chosen) {
      setListError("");
      setListState("loading");
    } else {
      setRows([]);
      setListError("");
      setListState("ready");
    }
    setFilters(next);
  };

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
        <Filter label="Status" value={filters.status} options={STATUSES} onChange={(status) => applyFilters({ ...filters, status })} />
        <Filter label="Origin" value={filters.origin} options={ORIGINS} onChange={(origin) => applyFilters({ ...filters, origin })} />
        <Filter label="Branch" value={filters.branch} options={BRANCHES} onChange={(branch) => applyFilters({ ...filters, branch })} />
        <Filter label="Category" value={filters.category} options={CATEGORIES} onChange={(category) => applyFilters({ ...filters, category })} />
        <button type="button" className="text-sm font-semibold text-sky-800 underline" onClick={() => applyFilters(emptyFilters)}>Clear filters</button>
      </form>
      {!filtered ? <p>Choose a status, origin, branch, or category to see incidents.</p> : null}
      {filtered && listState === "loading" ? <p role="status">Loading incidents…</p> : null}
      {filtered && listState === "error" ? (
        <div role="alert">
          <p>{listError}</p>
          <button type="button" className="mt-2 underline" onClick={() => void refreshList(filters)}>Try again</button>
        </div>
      ) : null}
      {filtered && listState === "ready" && rows.length === 0 ? (
        <p>No incidents match these filters.</p>
      ) : null}
      {filtered && listState === "ready" && rows.length > 0 ? (
        <ul className="space-y-3">
          {rows.map((row) => (
            <li key={row.id} className="rounded-xl border border-slate-200 bg-white p-4">
              <p className="font-semibold text-slate-900">{row.title}</p>
              <p className="mt-1 text-sm text-slate-600">
                {labelFor(CATEGORIES, row.category)} · {labelFor(STATUSES, row.status)} · {labelFor(ORIGINS, row.origin)} · {labelFor(BRANCHES, row.branch)} · {row.created_at.slice(0, 10)}
              </p>
              <button type="button" onClick={() => setOpenId(openId === row.id ? null : row.id)} className="mt-3 rounded-md border border-slate-300 px-3 py-1 text-sm font-semibold text-slate-800">
                {openId === row.id ? "Hide incident" : "View incident"}
              </button>
              {openId === row.id ? <IncidentReport row={row} /> : null}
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

function IncidentReport({ row }: { row: Incident }) {
  return (
    <div className="mt-3 space-y-2 rounded-md border border-slate-200 bg-slate-50 p-3 text-sm text-slate-800">
      <p><span className="font-semibold">Description</span></p>
      <p className="whitespace-pre-wrap">{row.description}</p>
      <p><span className="font-semibold">Category</span> {labelFor(CATEGORIES, row.category)}</p>
      <p><span className="font-semibold">Status</span> {labelFor(STATUSES, row.status)}</p>
      <p><span className="font-semibold">Origin</span> {labelFor(ORIGINS, row.origin)}</p>
      <p><span className="font-semibold">Branch</span> {labelFor(BRANCHES, row.branch)}</p>
      <p><span className="font-semibold">Reported</span> {row.created_at.slice(0, 10)}</p>
      <p><span className="font-semibold">Updated</span> {row.updated_at.slice(0, 10)}</p>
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
