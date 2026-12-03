"use client";

import Link from "next/link";
import { useState, type FormEvent } from "react";
import { ApiValidationError, toUserMessage } from "@/lib/apiClient";
import {
  BRANCHES,
  CATEGORIES,
  ORIGINS,
  PRIVACY_NOTICE,
  clientErrors,
  createIncident,
  isTimeout,
  type IncidentDraft,
} from "@/lib/incidentManager";

const empty: IncidentDraft = {
  title: "",
  description: "",
  category: "patient_experience",
  origin: "customer",
  branch: "central",
};

export function IncidentForm() {
  const [draft, setDraft] = useState<IncidentDraft>(empty);
  const [errors, setErrors] = useState<{ field: string; message: string }[]>([]);
  const [formError, setFormError] = useState<string | null>(null);
  const [pending, setPending] = useState(false);
  const [createdId, setCreatedId] = useState<string | null>(null);

  const messageFor = (field: string) => errors.find((item) => item.field === field)?.message;

  const onSubmit = async (event: FormEvent) => {
    event.preventDefault();
    const nextErrors = clientErrors(draft);
    setErrors(nextErrors);
    setFormError(null);
    if (nextErrors.length > 0) {
      document.getElementById(nextErrors[0].field)?.focus();
      return;
    }
    setPending(true);
    try {
      const created = await createIncident({
        ...draft,
        title: draft.title.trim(),
        description: draft.description.trim(),
      });
      setDraft(empty);
      setErrors([]);
      setCreatedId(created.id);
    } catch (err) {
      if (err instanceof ApiValidationError) setErrors(err.errors);
      if (isTimeout(err)) {
        setFormError("The request timed out. Your report may already be saved. Check the incident list before trying again.");
      } else if (!(err instanceof ApiValidationError)) {
        setFormError(toUserMessage(err));
      }
    } finally {
      setPending(false);
    }
  };

  return (
    <form onSubmit={onSubmit} className="mx-auto max-w-2xl space-y-5" noValidate>
      <div>
        <h2 className="text-2xl font-semibold text-slate-900">Register an incident</h2>
        <p className="mt-2 text-sm text-slate-600">Status, id, and timestamps are assigned when the report is saved.</p>
      </div>
      {createdId ? (
        <p className="rounded-md border border-emerald-300 bg-emerald-50 p-3 text-sm text-emerald-900" role="status">
          Incident saved. <Link className="font-semibold underline" href="/incidents">View the list</Link>
        </p>
      ) : null}
      {formError ? (
        <p className="rounded-md border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900" role="alert">{formError}</p>
      ) : null}
      {errors.length > 0 ? (
        <div className="rounded-md border border-rose-300 bg-rose-50 p-3 text-sm text-rose-900" role="alert">
          <p className="font-semibold">Please check the highlighted fields.</p>
          <ul className="mt-2 list-disc pl-5">
            {errors.map((item) => <li key={item.field}>{item.message}</li>)}
          </ul>
        </div>
      ) : null}
      <label className="block text-sm font-semibold text-slate-900" htmlFor="title">
        Title
        <input id="title" value={draft.title} aria-invalid={Boolean(messageFor("title"))} aria-describedby="title-warning" onChange={(event) => setDraft({ ...draft, title: event.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 font-normal" />
      </label>
      <p id="title-warning" className="text-sm font-semibold text-slate-900">{PRIVACY_NOTICE}</p>
      {messageFor("title") ? <p className="text-sm text-rose-800">{messageFor("title")}</p> : null}
      <label className="block text-sm font-semibold text-slate-900" htmlFor="description">
        Description
        <p id="privacy-notice" className="mt-2 rounded-md border-2 border-slate-900 bg-amber-100 p-3 text-base font-semibold text-slate-950">{PRIVACY_NOTICE}</p>
        <textarea id="description" value={draft.description} aria-invalid={Boolean(messageFor("description"))} aria-describedby="privacy-notice" onChange={(event) => setDraft({ ...draft, description: event.target.value })} className="mt-2 min-h-32 w-full rounded-md border border-slate-300 px-3 py-2 font-normal" />
      </label>
      {messageFor("description") ? <p className="text-sm text-rose-800">{messageFor("description")}</p> : null}
      <label className="block text-sm font-semibold text-slate-900" htmlFor="category">
        Category
        <select id="category" value={draft.category} onChange={(event) => setDraft({ ...draft, category: event.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 font-normal">
          {CATEGORIES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <label className="block text-sm font-semibold text-slate-900" htmlFor="origin">
        Origin
        <select id="origin" value={draft.origin} onChange={(event) => setDraft({ ...draft, origin: event.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 font-normal">
          {ORIGINS.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <label className={`block rounded-md p-3 text-sm font-semibold text-slate-900 ${draft.origin === "branch" ? "border-4 border-sky-800 bg-sky-100" : "border border-slate-200"}`} htmlFor="branch">
        Branch
        {draft.origin === "branch" ? <p className="mt-1 font-medium">A branch origin still needs the reporting clinic selected here.</p> : null}
        <select id="branch" value={draft.branch} aria-invalid={Boolean(messageFor("branch"))} onChange={(event) => setDraft({ ...draft, branch: event.target.value })} className="mt-1 w-full rounded-md border border-slate-300 px-3 py-2 font-normal">
          {BRANCHES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </label>
      <button type="submit" disabled={pending} className="rounded-md bg-sky-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60">
        {pending ? "Saving…" : "Save incident"}
      </button>
    </form>
  );
}
