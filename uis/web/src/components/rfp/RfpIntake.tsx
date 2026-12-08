"use client";

import { FormEvent, useEffect, useRef, useState } from "react";
import { getAccessToken, toUserMessage } from "@/lib/apiClient";
import {
  applyArrival,
  connectRfpStream,
  mergeTicketLists,
  rememberNotice,
  type ArrivalNotice,
  type ConnectionState,
  type StreamHandlers,
} from "@/lib/rfpEvents";
import {
  ApprovalView,
  DECISION_REASONS,
  DecisionBody,
  DepartmentView,
  MAX_PDF_BYTES,
  RfpApprovalStartError,
  TicketDetail,
  TicketSummary,
  getFinalDocument,
  getTicket,
  isTerminal,
  listTickets,
  messageForAccepted,
  reprocessTicket,
  startApproval,
  startGeneration,
  submitDecision,
  uploadRfp,
} from "@/lib/rfp";

type Props = {
  pollDelayMs?: number;
  arrivalConnect?: (handlers: StreamHandlers, signal: AbortSignal) => Promise<void>;
};

export function RfpIntake({ pollDelayMs = 1000, arrivalConnect = connectRfpStream }: Props) {
  const [file, setFile] = useState<File | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [tickets, setTickets] = useState<TicketSummary[]>([]);
  const [detail, setDetail] = useState<TicketDetail | null>(null);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [pollToken, setPollToken] = useState(0);
  const [generating, setGenerating] = useState(false);
  const [documentText, setDocumentText] = useState<string | null>(null);
  const [decidingId, setDecidingId] = useState<string | null>(null);
  const [notices, setNotices] = useState<ArrivalNotice[]>([]);
  const [streamState, setStreamState] = useState<ConnectionState | null>(null);
  const busy = useRef(false);

  useEffect(() => {
    let cancelled = false;
    listTickets()
      .then((items) => {
        if (!cancelled) setTickets((current) => mergeTicketLists(current, items));
      })
      .catch((err: unknown) => {
        if (!cancelled) setError(toUserMessage(err));
      });
    return () => {
      cancelled = true;
    };
  }, [pollToken]);

  useEffect(() => {
    if (!getAccessToken()) return;
    const controller = new AbortController();
    void arrivalConnect(
      {
        onState: (state) => {
          if (!controller.signal.aborted) setStreamState(state);
        },
        onArrival: (arrival) => {
          setNotices((current) => rememberNotice(current, arrival));
          setTickets((current) => applyArrival(current, arrival));
        },
        onReconcile: (items) => {
          setTickets((current) => mergeTicketLists(current, items));
        },
      },
      controller.signal,
    );
    return () => controller.abort();
  }, [arrivalConnect]);

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    let timer = 0;
    let delay = pollDelayMs;

    const tick = async () => {
      try {
        const next = await getTicket(activeId);
        if (cancelled) return;
        setDetail(next);
        if (isTerminal(next)) return;
        delay = Math.min(delay * 2, 8000);
        timer = window.setTimeout(() => {
          void tick();
        }, delay);
      } catch (err: unknown) {
        if (!cancelled) setError(toUserMessage(err));
      }
    };

    timer = window.setTimeout(() => {
      void tick();
    }, delay);
    return () => {
      cancelled = true;
      window.clearTimeout(timer);
    };
  }, [activeId, pollDelayMs, pollToken]);

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    if (busy.current) return;
    if (!file) {
      setError("Choose a PDF to upload.");
      return;
    }
    if (file.size > MAX_PDF_BYTES) {
      setError("That PDF is too large. The limit is 10 MB.");
      return;
    }
    busy.current = true;
    setUploading(true);
    setError(null);
    try {
      const accepted = await uploadRfp(file);
      setActiveId(accepted.ticket_id);
      setDetail({
        ticket_id: accepted.ticket_id,
        status: accepted.status,
        processing_state: accepted.processing_state,
        outcome_reason_code: null,
        message: messageForAccepted(accepted.processing_state),
        contains_phi: false,
        requires_compliance_review: false,
        metadata: null,
        departments: [],
      });
      setPollToken((value) => value + 1);
      setFile(null);
    } catch (err: unknown) {
      setError(toUserMessage(err));
    } finally {
      busy.current = false;
      setUploading(false);
    }
  }

  async function onGenerate() {
    if (!detail || busy.current) return;
    busy.current = true;
    setGenerating(true);
    setError(null);
    try {
      const accepted = await startGeneration(detail.ticket_id);
      setActiveId(accepted.ticket_id);
      setDetail({
        ...detail,
        status: accepted.status,
        processing_state: accepted.processing_state,
        part2_ready: accepted.part2_ready,
        message:
          accepted.processing_state === "failed"
            ? "Drafting did not finish. You can try generation again."
            : "Proposal drafts are being written. This is not an approval.",
      });
      setPollToken((value) => value + 1);
    } catch (err: unknown) {
      setError(toUserMessage(err));
    } finally {
      busy.current = false;
      setGenerating(false);
    }
  }

  async function onStartApproval() {
    if (!detail || busy.current) return;
    busy.current = true;
    setError(null);
    try {
      const accepted = await startApproval(detail.ticket_id);
      setActiveId(accepted.ticket_id);
      setDetail({
        ...detail,
        status: accepted.status,
        processing_state: accepted.processing_state,
        part2_ready: accepted.part2_ready,
        message:
          accepted.processing_state === "failed"
            ? "Approval review did not start. You can try again."
            : "Approval review is starting.",
      });
      setPollToken((value) => value + 1);
    } catch (err: unknown) {
      setError(err instanceof RfpApprovalStartError ? err.message : toUserMessage(err));
    } finally {
      busy.current = false;
    }
  }

  async function onDecision(departmentId: string, body: DecisionBody) {
    if (!detail || decidingId) return;
    setDecidingId(departmentId);
    setError(null);
    try {
      const accepted = await submitDecision(detail.ticket_id, departmentId, body);
      setDetail({
        ...detail,
        status: accepted.status,
        processing_state: accepted.processing_state,
        message: "That decision was sent. The other departments stay available.",
      });
      setPollToken((value) => value + 1);
    } catch (err: unknown) {
      setError(toUserMessage(err));
    } finally {
      setDecidingId(null);
    }
  }

  async function onOpenDocument() {
    if (!detail || busy.current) return;
    busy.current = true;
    setError(null);
    try {
      const document = await getFinalDocument(detail.ticket_id);
      setDocumentText(document.rendered_markdown);
    } catch (err: unknown) {
      setError(toUserMessage(err));
    } finally {
      busy.current = false;
    }
  }

  async function onRetry() {
    if (!detail || busy.current) return;
    busy.current = true;
    setError(null);
    try {
      const accepted = await reprocessTicket(detail.ticket_id);
      setActiveId(accepted.ticket_id);
      setDetail({
        ...detail,
        status: accepted.status,
        processing_state: accepted.processing_state,
        message: messageForAccepted(accepted.processing_state),
        metadata: null,
        departments: [],
      });
      setPollToken((value) => value + 1);
    } catch (err: unknown) {
      setError(toUserMessage(err));
    } finally {
      busy.current = false;
    }
  }

  return (
    <section className="mx-auto max-w-5xl space-y-8">
      <header>
        <h2 className="text-2xl font-semibold text-slate-900">RFP intake</h2>
      </header>

      <form onSubmit={onSubmit} className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm">
        <div className="space-y-2">
          <label htmlFor="rfp-file" className="block text-sm font-medium text-slate-800">
            RFP PDF
          </label>
          <input
            id="rfp-file"
            type="file"
            accept="application/pdf,.pdf"
            className="block w-full text-sm text-slate-700 file:mr-4 file:rounded-md file:border-0 file:bg-blue-600 file:px-3 file:py-2 file:text-sm file:font-semibold file:text-white focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          <p className="text-sm text-slate-600">PDF only. Maximum size 10 MB.</p>
        </div>
        <button
          type="submit"
          disabled={uploading}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          {uploading ? "Uploading" : "Upload PDF"}
        </button>
      </form>

      {streamState ? (
        <div aria-live="polite" className="space-y-3">
          <p className="text-sm text-slate-700">{streamLabel(streamState)}</p>
          {notices.map((notice) => (
            <div key={notice.ticket_id} className="rounded-xl border border-blue-200 bg-blue-50 p-4">
              <p className="text-sm font-semibold text-blue-900">New RFP — needs processing</p>
              <p className="mt-1 text-sm text-slate-800">{notice.client_name || notice.ticket_id}</p>
              <button
                type="button"
                className="mt-2 text-sm font-semibold text-blue-700 underline focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-700"
                onClick={() => {
                  setActiveId(notice.ticket_id);
                  setPollToken((value) => value + 1);
                }}
              >
                Open {notice.ticket_id}
              </button>
            </div>
          ))}
        </div>
      ) : null}

      {error ? (
        <p role="alert" className="rounded-md border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-800">
          {error}
        </p>
      ) : null}

      {detail ? (
        <TicketPanel
          detail={detail}
          generating={busy.current}
          decidingId={decidingId}
          documentText={documentText}
          onGenerate={() => void onGenerate()}
          onStartApproval={() => void onStartApproval()}
          onDecision={(departmentId, body) => void onDecision(departmentId, body)}
          onOpenDocument={() => void onOpenDocument()}
          onRetry={() => void onRetry()}
        />
      ) : null}

      <div className="space-y-3">
        <h3 className="text-lg font-semibold text-slate-900">Tickets</h3>
        {tickets.length === 0 ? (
          <p className="text-sm text-slate-600">No intake tickets yet.</p>
        ) : (
          <ul className="divide-y divide-slate-200 rounded-xl border border-slate-200 bg-white">
            {tickets.map((ticket) => (
              <li key={ticket.ticket_id}>
                <button
                  type="button"
                  className="flex w-full items-center justify-between px-4 py-3 text-left text-sm hover:bg-slate-50 focus-visible:outline focus-visible:outline-2 focus-visible:outline-blue-700"
                  onClick={() => {
                    setActiveId(ticket.ticket_id);
                    setPollToken((value) => value + 1);
                  }}
                >
                  <span className="font-medium text-slate-800">{ticket.client_name || ticket.ticket_id}</span>
                  <span className="text-slate-600">{ticket.status}</span>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>
    </section>
  );
}

function streamLabel(state: ConnectionState): string {
  if (state === "connecting") return "Connecting to RFP arrivals";
  if (state === "live") return "RFP arrivals are live";
  if (state === "reconnecting") return "Reconnecting to RFP arrivals";
  return "RFP arrivals are unavailable";
}

function progressLabel(status: string, processing: string): string {
  if (processing === "queued" || processing === "running" || processing === "retrying") {
    if (status === "drafting" || status === "under_evaluation") return "Drafts in progress";
    if (status === "waiting_for_approval") return "Review in progress";
    return "Intake in progress";
  }
  if (status === "needs_human_review") return "Needs review";
  if (status === "waiting_for_approval") return "In review";
  if (status === "intake_complete") return "Intake complete";
  if (status === "done") return "Complete";
  if (status === "discarded") return "Closed";
  if (processing === "failed") return "Stopped";
  return "In progress";
}

function TicketPanel({
  detail,
  generating,
  decidingId,
  documentText,
  onGenerate,
  onStartApproval,
  onDecision,
  onOpenDocument,
  onRetry,
}: {
  detail: TicketDetail;
  generating: boolean;
  decidingId: string | null;
  documentText: string | null;
  onGenerate: () => void;
  onStartApproval: () => void;
  onDecision: (departmentId: string, body: DecisionBody) => void;
  onOpenDocument: () => void;
  onRetry: () => void;
}) {
  const running = !isTerminal(detail);
  const intakeFailed = detail.processing_state === "failed" && detail.status === "analyzing";
  const canGenerate =
    (detail.status === "intake_complete" && detail.processing_state === "succeeded") ||
    ((detail.status === "drafting" || detail.status === "under_evaluation") &&
      detail.processing_state === "failed");
  const canStartApproval =
    detail.status !== "waiting_for_approval" &&
    detail.status !== "done" &&
    (detail.part2_ready ||
      ((detail.status === "under_evaluation" || detail.status === "needs_human_review") &&
        detail.processing_state === "failed"));
  const approvals = new Map((detail.approvals ?? []).map((item) => [item.department_id, item]));
  const documentReady = detail.status === "done" && detail.final_document?.available === true;
  return (
    <article className="space-y-4 rounded-xl border border-slate-200 bg-white p-6 shadow-sm" aria-live="polite">
      <p role="status" className="text-sm font-medium text-slate-800">
        {detail.message}
      </p>
      {canGenerate ? (
        <button
          type="button"
          onClick={onGenerate}
          disabled={generating}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:bg-slate-300"
        >
          Generate proposal drafts
        </button>
      ) : null}
      {canStartApproval ? (
        <button
          type="button"
          onClick={onStartApproval}
          className="rounded-md bg-blue-600 px-4 py-2 text-sm font-semibold text-white hover:bg-blue-700"
        >
          Start approval review
        </button>
      ) : null}
      {documentReady ? (
        <button
          type="button"
          onClick={onOpenDocument}
          className="rounded-md border border-blue-700 px-3 py-2 text-sm font-semibold text-blue-800"
        >
          Open final document
        </button>
      ) : null}
      {documentText ? (
        <pre className="overflow-x-auto whitespace-pre-wrap rounded-lg bg-slate-50 p-4 text-sm text-slate-800">
          {documentText}
        </pre>
      ) : null}
      {running ? <p className="text-sm text-slate-600">{progressLabel(detail.status, detail.processing_state)}</p> : null}
      {intakeFailed ? (
        <button
          type="button"
          onClick={onRetry}
          className="rounded-md border border-blue-700 px-3 py-2 text-sm font-semibold text-blue-800"
        >
          Retry intake
        </button>
      ) : null}
      {detail.metadata ? (
        <dl className="grid gap-3 text-sm text-slate-800 sm:grid-cols-2">
          <div>
            <dt className="font-semibold">Client</dt>
            <dd>{detail.metadata.client_name || "Not stated"}</dd>
          </div>
          <div>
            <dt className="font-semibold">Country</dt>
            <dd>{detail.metadata.client_country || "Not stated"}</dd>
          </div>
          <div>
            <dt className="font-semibold">Program</dt>
            <dd>{detail.metadata.program_type?.replaceAll("_", " ") || "Not stated"}</dd>
          </div>
          <div>
            <dt className="font-semibold">Currency</dt>
            <dd>{detail.metadata.currency || "Not stated"}</dd>
          </div>
          <div>
            <dt className="font-semibold">Population</dt>
            <dd>{detail.metadata.covered_population ?? "Not stated"}</dd>
          </div>
          <div>
            <dt className="font-semibold">Proposal deadline</dt>
            <dd>{detail.metadata.deadline || "Not stated"}</dd>
          </div>
          <div className="sm:col-span-2">
            <dt className="font-semibold">Readability</dt>
            <dd>
              Flesch {detail.metadata.readability.flesch_reading_ease ?? "n/a"}, grade{" "}
              {detail.metadata.readability.flesch_kincaid_grade ?? "n/a"}, fog{" "}
              {detail.metadata.readability.gunning_fog ?? "n/a"}. {detail.metadata.readability.word_count ?? 0} words,{" "}
              {detail.metadata.readability.page_count ?? 0} pages.
            </dd>
          </div>
        </dl>
      ) : null}
      <div className="grid gap-4 md:grid-cols-3">
        {detail.departments.map((department) => (
          <DepartmentCard
            key={department.department_id}
            department={department}
            approval={approvals.get(department.department_id)}
            deciding={decidingId === department.department_id}
            onDecision={onDecision}
          />
        ))}
      </div>
    </article>
  );
}

function DepartmentCard({
  department,
  approval,
  deciding,
  onDecision,
}: {
  department: DepartmentView;
  approval?: ApprovalView;
  deciding: boolean;
  onDecision: (departmentId: string, body: DecisionBody) => void;
}) {
  const [reason, setReason] = useState<string>(DECISION_REASONS[0][0]);
  const [comment, setComment] = useState("");
  const [resolution, setResolution] = useState("reduce_proposed_population");
  const [population, setPopulation] = useState("");
  const [capacity, setCapacity] = useState("");
  const [confirm, setConfirm] = useState<DecisionBody | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const capacityConflict = (approval?.conflicts ?? []).find((item) => item.trigger_id === "capacity-vs-population" && item.can_resolve);

  useEffect(() => {
    if (confirm) confirmRef.current?.focus();
  }, [confirm]);

  function submit(decision: DecisionBody["decision"]) {
    if (!approval || approval.content_version == null) return;
    const body: DecisionBody = { decision, content_version: approval.content_version };
    if (decision !== "approve") {
      body.reason_code = reason;
      body.comment = comment.trim();
      if (!body.comment) return;
    }
    if (capacityConflict && decision === "request_changes") {
      body.resolution_action = resolution;
      const count = Number(resolution === "reduce_proposed_population" ? population : capacity);
      if (!Number.isInteger(count)) return;
      if (resolution === "reduce_proposed_population") body.proposed_population = count;
      else body.assumed_capacity = count;
    }
    if (decision === "request_changes") onDecision(department.department_id, body);
    else setConfirm(body);
  }

  return (
    <section className="rounded-lg border border-slate-200 bg-blue-50 p-4">
      <h3 className="text-sm font-semibold text-slate-900">{department.department_name}</h3>
      <p className="mt-1 text-sm text-slate-700">{approval?.owner_name || department.owner_name}</p>
      {approval ? (
        <p className="mt-1 text-sm text-slate-700">
          Version {approval.content_version ?? 1}. Revisions {approval.revision_rounds}. Status {approval.status}.
        </p>
      ) : null}
      {department.generation_status === "needs_human_review" ? (
        <p className="mt-2 text-sm font-semibold text-slate-900">Provisional - human review required</p>
      ) : null}
      {department.draft_content ? <p className="mt-2 text-sm text-slate-800">{department.draft_content}</p> : null}
      {department.evaluation ? (
        <ul className="mt-2 text-sm text-slate-700">
          <li>Readability: {department.evaluation.readability?.pass ? "pass" : "fail"}</li>
          <li>Relevance: {department.evaluation.relevance?.pass ? "pass" : "fail"}</li>
          <li>Compliance: {department.evaluation.compliance?.pass ? "pass" : "fail"}</li>
          <li>Overall: {department.evaluation.overall_pass ? "pass" : "fail"}</li>
          <li>Attempts: {department.generation_attempts ?? 0}</li>
        </ul>
      ) : null}
      {approval?.evaluation_summary?.hard_blockers?.length ? (
        <p className="mt-2 text-sm font-semibold text-slate-900">
          Hard blocker: {approval.evaluation_summary.hard_blockers.join(", ")}
        </p>
      ) : null}
      {(approval?.conflicts ?? []).map((conflict) => (
        <p key={conflict.trigger_id} className="mt-2 text-sm text-slate-800">
          Arbiter {conflict.arbiter_name}. Trigger {conflict.trigger_id}. Actions {conflict.allowed_actions.join(", ")}.
        </p>
      ))}
      {approval?.can_decide ? (
        <div className="mt-3 space-y-2">
          {approval.allowed_decisions.includes("reject") || approval.allowed_decisions.includes("request_changes") ? (
            <>
              <label className="block text-xs font-semibold text-slate-700" htmlFor={`reason-${department.department_id}`}>
                Reason
              </label>
              <select
                id={`reason-${department.department_id}`}
                className="w-full rounded-md border border-slate-300 bg-white px-2 py-1 text-sm"
                value={reason}
                onChange={(event) => setReason(event.target.value)}
              >
                {DECISION_REASONS.map(([value, label]) => (
                  <option key={value} value={value}>
                    {label}
                  </option>
                ))}
              </select>
              <label className="block text-xs font-semibold text-slate-700" htmlFor={`comment-${department.department_id}`}>
                Comment
              </label>
              <textarea
                id={`comment-${department.department_id}`}
                className="w-full rounded-md border border-slate-300 bg-white px-2 py-1 text-sm"
                value={comment}
                onChange={(event) => setComment(event.target.value)}
              />
            </>
          ) : null}
          {capacityConflict ? (
            <>
              <label className="block text-xs font-semibold text-slate-700" htmlFor={`action-${department.department_id}`}>
                Capacity action
              </label>
              <select
                id={`action-${department.department_id}`}
                className="w-full rounded-md border border-slate-300 bg-white px-2 py-1 text-sm"
                value={resolution}
                onChange={(event) => setResolution(event.target.value)}
              >
                <option value="reduce_proposed_population">Reduce proposed population</option>
                <option value="add_capacity_assumption">Add capacity assumption</option>
              </select>
              <input
                aria-label={resolution === "reduce_proposed_population" ? "Proposed population" : "Assumed capacity"}
                className="w-full rounded-md border border-slate-300 bg-white px-2 py-1 text-sm"
                inputMode="numeric"
                value={resolution === "reduce_proposed_population" ? population : capacity}
                onChange={(event) =>
                  resolution === "reduce_proposed_population" ? setPopulation(event.target.value) : setCapacity(event.target.value)
                }
              />
            </>
          ) : null}
          <div className="flex flex-wrap gap-2">
            {approval.allowed_decisions.includes("approve") || approval.hard_blocked ? (
              <button
                type="button"
                disabled={deciding || approval.hard_blocked || !approval.allowed_decisions.includes("approve")}
                onClick={() => submit("approve")}
                className="rounded-md bg-blue-600 px-3 py-2 text-sm font-semibold text-white disabled:cursor-not-allowed disabled:bg-slate-300"
              >
                Approve
              </button>
            ) : null}
            {approval.allowed_decisions.includes("request_changes") ? (
              <button
                type="button"
                disabled={deciding}
                onClick={() => submit("request_changes")}
                className="rounded-md border border-blue-700 px-3 py-2 text-sm font-semibold text-blue-800 disabled:cursor-not-allowed"
              >
                Request changes
              </button>
            ) : null}
            {approval.allowed_decisions.includes("reject") ? (
              <button
                type="button"
                disabled={deciding}
                onClick={() => submit("reject")}
                className="rounded-md border border-slate-400 px-3 py-2 text-sm font-semibold text-slate-800 disabled:cursor-not-allowed"
              >
                Reject
              </button>
            ) : null}
          </div>
        </div>
      ) : null}
      {confirm ? (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby={`confirm-${department.department_id}`}
          className="mt-3 space-y-2 rounded-md border border-slate-300 bg-white p-3"
          onKeyDown={(event) => {
            if (event.key === "Escape") setConfirm(null);
          }}
        >
          <h4 id={`confirm-${department.department_id}`} className="text-sm font-semibold text-slate-900">
            Confirm {confirm.decision === "approve" ? "approval" : "rejection"}
          </h4>
          <div className="flex gap-2">
            <button
              ref={confirmRef}
              type="button"
              onClick={() => {
                const body = confirm;
                setConfirm(null);
                onDecision(department.department_id, body);
              }}
              className="rounded-md bg-blue-600 px-3 py-2 text-sm font-semibold text-white"
            >
              Confirm
            </button>
            <button
              type="button"
              onClick={() => setConfirm(null)}
              className="rounded-md border border-slate-400 px-3 py-2 text-sm font-semibold text-slate-800"
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}
      <h4 className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-600">Key aspects</h4>
      <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-slate-800">
        {department.key_aspects.map((aspect) => (
          <li key={aspect}>{aspect}</li>
        ))}
      </ul>
      <h4 className="mt-3 text-xs font-semibold uppercase tracking-wide text-slate-600">Open questions</h4>
      <ul className="mt-1 list-disc space-y-1 pl-4 text-sm text-slate-800">
        {department.open_questions.length === 0 ? <li>None recorded.</li> : null}
        {department.open_questions.map((question) => (
          <li key={question}>{question}</li>
        ))}
      </ul>
    </section>
  );
}
