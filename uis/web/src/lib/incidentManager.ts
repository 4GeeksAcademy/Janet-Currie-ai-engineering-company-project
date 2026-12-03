import { ApiTimeoutError, apiFetch, parseError, readJson } from "@/lib/apiClient";

export const PRIVACY_NOTICE =
  "Do not enter patient names, dates of birth, medical record numbers, contact details, or other identifying patient information.";

export const BRANCHES = [
  ["central", "Central — Austin Main Clinic"],
  ["austin_north", "Austin — North"],
  ["dallas_uptown", "Dallas Uptown"],
  ["houston_med_center", "Houston Medical Center"],
  ["san_antonio_west", "San Antonio West"],
  ["miami_brickell", "Miami Brickell"],
  ["miami_doral", "Miami Doral"],
  ["orlando_east", "Orlando East"],
  ["tampa_bay", "Tampa Bay"],
  ["atlanta_midtown", "Atlanta Midtown"],
  ["savannah", "Savannah"],
  ["london_city", "London City"],
  ["london_west", "London West End"],
  ["manchester_central", "Manchester Central"],
] as const;

export const CATEGORIES = [
  ["clinical_equipment", "Clinical equipment"],
  ["it_system", "IT system"],
  ["billing_error", "Billing error"],
  ["compliance_breach", "Compliance breach"],
  ["patient_experience", "Patient experience"],
  ["staff_issue", "Staff issue"],
  ["facility_issue", "Facility issue"],
  ["referral_issue", "Referral issue"],
  ["other", "Other"],
] as const;

export const STATUSES = [
  ["open", "Open"],
  ["in_progress", "In progress"],
  ["resolved", "Resolved"],
  ["discarded", "Discarded"],
] as const;

export const ORIGINS = [
  ["customer", "Customer"],
  ["branch", "Branch"],
  ["internal", "Internal"],
] as const;

const NEXT: Record<string, string[]> = {
  open: ["in_progress", "discarded"],
  in_progress: ["resolved", "discarded"],
  resolved: [],
  discarded: [],
};

export type Incident = {
  id: string;
  title: string;
  description: string;
  category: string;
  status: string;
  origin: string;
  branch: string;
  created_at: string;
  updated_at: string;
};

export type IncidentSummary = {
  total: number;
  by_status: Record<string, number>;
  by_category: Record<string, number>;
  by_origin: Record<string, number>;
  by_branch: Record<string, number>;
};

export type IncidentDraft = {
  title: string;
  description: string;
  category: string;
  origin: string;
  branch: string;
};

export function labelFor(pairs: readonly (readonly [string, string])[], value: string): string {
  return pairs.find(([key]) => key === value)?.[1] ?? value;
}

export function nextStatuses(status: string): string[] {
  return NEXT[status] ?? [];
}

export function clientErrors(draft: IncidentDraft): { field: string; message: string }[] {
  const errors: { field: string; message: string }[] = [];
  if (!draft.title.trim()) errors.push({ field: "title", message: "Enter an incident title." });
  else if (draft.title.trim().length > 120) errors.push({ field: "title", message: "Use 120 characters or fewer." });
  if (!draft.description.trim()) errors.push({ field: "description", message: "Enter an incident description." });
  if (!CATEGORIES.some(([value]) => value === draft.category)) {
    errors.push({ field: "category", message: "Choose a category." });
  }
  if (!ORIGINS.some(([value]) => value === draft.origin)) {
    errors.push({ field: "origin", message: "Choose an origin." });
  }
  if (!BRANCHES.some(([value]) => value === draft.branch)) {
    errors.push({ field: "branch", message: "Choose a branch." });
  }
  return errors;
}

async function send<T>(path: string, options: RequestInit = {}): Promise<T> {
  const response = await apiFetch(path, options);
  if (!response.ok) await parseError(response);
  return readJson<T>(response);
}

export async function createIncident(draft: IncidentDraft): Promise<Incident> {
  return send<Incident>("/api/incidents", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(draft),
  });
}

export async function listIncidents(filters: Record<string, string>, signal?: AbortSignal): Promise<Incident[]> {
  const params = new URLSearchParams();
  for (const [key, value] of Object.entries(filters)) {
    if (value) params.set(key, value);
  }
  const query = params.toString();
  return send<Incident[]>(`/api/incidents${query ? `?${query}` : ""}`, { signal });
}

export async function loadSummary(signal?: AbortSignal): Promise<IncidentSummary> {
  return send<IncidentSummary>("/api/incidents/summary", { signal });
}

export async function changeIncidentStatus(id: string, status: string): Promise<Incident> {
  return send<Incident>(`/api/incidents/${id}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
}

export function isTimeout(err: unknown): boolean {
  return err instanceof ApiTimeoutError;
}
