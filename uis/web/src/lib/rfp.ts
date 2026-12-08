import { apiFetch, parseError, readJson } from "@/lib/apiClient";

export const MAX_PDF_BYTES = 10 * 1024 * 1024;

export type TicketAccepted = {
  ticket_id: string;
  status: string;
  processing_state: string;
  part2_ready?: boolean;
};

export type TicketSummary = TicketAccepted & {
  client_name?: string | null;
  client_country?: string | null;
  program_type?: string | null;
  outcome_reason_code?: string | null;
  created_at?: string;
  updated_at?: string;
};

export type DepartmentView = {
  department_id: string;
  department_name: string;
  owner_name: string;
  key_aspects: string[];
  open_questions: string[];
  draft_content?: string | null;
  generation_status?: string | null;
  generation_attempts?: number | null;
  evaluation?: {
    overall_pass?: boolean;
    readability?: { pass?: boolean };
    relevance?: { pass?: boolean };
    compliance?: { pass?: boolean };
  } | null;
};

export type TicketDetail = {
  ticket_id: string;
  status: string;
  processing_state: string;
  outcome_reason_code: string | null;
  message: string;
  part2_ready?: boolean;
  contains_phi: boolean;
  requires_compliance_review: boolean;
  metadata: {
    rfp_id: string;
    client_name: string | null;
    client_country: string | null;
    program_type: string | null;
    covered_population: number | null;
    deadline: string | null;
    budget_range: string | null;
    departments_needed: string[];
    currency: string | null;
    readability: {
      flesch_reading_ease: number | null;
      flesch_kincaid_grade: number | null;
      gunning_fog: number | null;
      word_count: number | null;
      sentence_count: number | null;
      character_count: number | null;
      page_count: number | null;
      metric_status: string | null;
    };
  } | null;
  departments: DepartmentView[];
  approvals?: ApprovalView[];
  finalization_eligible?: boolean;
  final_document?: FinalDocumentMeta | null;
};

export type ApprovalView = {
  department_id: string;
  status: string;
  owner_name: string;
  content_version: number | null;
  revision_rounds: number;
  can_decide: boolean;
  allowed_decisions: string[];
  hard_blocked: boolean;
  evaluation_summary: {
    overall_pass?: boolean;
    hard_blockers?: string[];
    disposition?: string;
  };
  conflicts: ConflictView[];
};

export type ConflictView = {
  trigger_id: string;
  arbiter_name: string;
  arbiter_department_id: string;
  affected_departments: string[];
  allowed_actions: string[];
  round_number: number;
  status: string;
  can_resolve: boolean;
};

export type FinalDocumentMeta = {
  final_document_id: string;
  currency: string;
  generated_at: string;
  available: boolean;
};

export type DecisionBody = {
  decision: "approve" | "reject" | "request_changes";
  content_version: number;
  reason_code?: string;
  comment?: string;
  resolution_action?: string;
  proposed_population?: number;
  assumed_capacity?: number;
};

export const DECISION_REASONS = [
  ["commercial_terms", "Commercial terms"],
  ["currency_or_pricing", "Currency or pricing"],
  ["clinical_scope", "Clinical scope"],
  ["capacity_needs_revision", "Capacity needs revision"],
  ["privacy_or_agreement", "Privacy or agreement"],
  ["other_safe_change", "Other safe change"],
  ["reject_current_version", "Reject current version"],
] as const;

export function isTerminal(ticket: {
  status: string;
  processing_state: string;
  part2_ready?: boolean;
}): boolean {
  if (
    ticket.processing_state === "queued" ||
    ticket.processing_state === "running" ||
    ticket.processing_state === "retrying"
  ) {
    return false;
  }
  if (ticket.status === "done" || ticket.status === "waiting_for_approval") return true;
  if (ticket.part2_ready) return true;
  if (
    ticket.status === "intake_complete" ||
    ticket.status === "discarded" ||
    ticket.status === "needs_human_review"
  ) {
    return true;
  }
  if (ticket.processing_state === "failed") return true;
  return ticket.status === "under_evaluation" && ticket.processing_state === "succeeded";
}

export function messageForAccepted(processingState: string): string {
  if (processingState === "failed") return "Intake did not finish. You can retry this ticket.";
  return "Intake is still running.";
}

export async function uploadRfp(file: File): Promise<TicketAccepted> {
  const body = new FormData();
  body.append("file", file);
  const response = await apiFetch("/rfp/tickets", { method: "POST", body });
  if (response.status === 503) {
    const accepted = await readJson<TicketAccepted>(response);
    if (accepted.ticket_id) return accepted;
  }
  if (!response.ok) {
    await parseError(response);
  }
  return readJson<TicketAccepted>(response);
}

export async function listTicketsPage(limit = 20, offset = 0): Promise<TicketSummary[]> {
  const response = await apiFetch(`/rfp/tickets?limit=${limit}&offset=${offset}`);
  if (!response.ok) {
    await parseError(response);
  }
  const payload = await readJson<{ items: TicketSummary[] }>(response);
  return payload.items;
}

export async function listTickets(): Promise<TicketSummary[]> {
  return listTicketsPage();
}

export async function listAllTickets(pageSize = 100): Promise<TicketSummary[]> {
  const items: TicketSummary[] = [];
  const pageCap = 50;
  for (let page = 0; page < pageCap; page += 1) {
    const batch = await listTicketsPage(pageSize, items.length);
    items.push(...batch);
    if (batch.length < pageSize) return items;
  }
  return items;
}

export async function getTicket(ticketId: string): Promise<TicketDetail> {
  const response = await apiFetch(`/rfp/tickets/${encodeURIComponent(ticketId)}`);
  if (!response.ok) {
    await parseError(response);
  }
  return readJson<TicketDetail>(response);
}

export async function startGeneration(ticketId: string): Promise<TicketAccepted> {
  const response = await apiFetch(`/rfp/tickets/${encodeURIComponent(ticketId)}/response-generation`, {
    method: "POST",
  });
  if (response.status === 503) {
    const accepted = await readJson<TicketAccepted>(response);
    if (accepted.ticket_id) return accepted;
  }
  if (!response.ok) {
    await parseError(response);
  }
  return readJson<TicketAccepted>(response);
}

export async function startApproval(ticketId: string): Promise<TicketAccepted> {
  const response = await apiFetch(`/rfp/tickets/${encodeURIComponent(ticketId)}/approval-workflow`, {
    method: "POST",
  });
  if (response.status === 503) {
    const accepted = await readJson<TicketAccepted>(response);
    if (accepted.ticket_id) return accepted;
  }
  if (response.status === 409) {
    const body = await response.json().catch(() => null);
    throw new RfpApprovalStartError(body?.detail === "Approval owners are not configured.");
  }
  if (!response.ok) {
    await parseError(response);
  }
  return readJson<TicketAccepted>(response);
}

export class RfpApprovalStartError extends Error {
  constructor(missingApprovers: boolean) {
    super(
      missingApprovers
        ? "Approval owners are not configured. Ask an administrator to assign the Revenue, Clinical, and Compliance approvers."
        : "Approval review could not start. Refresh the ticket and try again.",
    );
    this.name = "RfpApprovalStartError";
  }
}

export async function submitDecision(
  ticketId: string,
  departmentId: string,
  body: DecisionBody,
): Promise<TicketAccepted & { department_id: string; content_version: number }> {
  const response = await apiFetch(
    `/rfp/tickets/${encodeURIComponent(ticketId)}/approvals/${encodeURIComponent(departmentId)}`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    },
  );
  if (!response.ok) {
    await parseError(response);
  }
  return readJson(response);
}

export async function getFinalDocument(ticketId: string): Promise<{
  ticket_id: string;
  rendered_markdown: string;
  currency: string;
  content_hash: string;
}> {
  const response = await apiFetch(`/rfp/tickets/${encodeURIComponent(ticketId)}/final-document`);
  if (!response.ok) {
    await parseError(response);
  }
  return readJson(response);
}

export async function reprocessTicket(ticketId: string): Promise<TicketAccepted> {
  const response = await apiFetch(`/rfp/tickets/${encodeURIComponent(ticketId)}/reprocess`, {
    method: "POST",
  });
  if (!response.ok) {
    await parseError(response);
  }
  return readJson<TicketAccepted>(response);
}
