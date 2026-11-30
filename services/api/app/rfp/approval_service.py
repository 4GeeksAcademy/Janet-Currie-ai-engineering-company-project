"""Orchestrate Part 3 on the existing ticket. The HTTP request does not wait for a person."""

from __future__ import annotations

import logging
import os
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from langgraph.checkpoint.sqlite import SqliteSaver

from app.celery_app import BrokerUnavailableError
from app.rfp.approval_repository import (
    add_event,
    add_traces,
    add_version,
    approval_for,
    approvals_for,
    approver_map,
    cases_for,
    event_for,
    events_for,
    final_document,
    latest_version,
    replace_cases,
    require_ticket,
    save_approval,
    set_progress,
    store_final_document,
    traces_for,
    versions_for,
)
from app.rfp.models import RfpApprovalEvent, RfpDepartmentApproval
from app.rfp.repository import (
    TicketConflict,
    TicketNotFound,
    is_part2_ready,
    load_response_packet,
    metadata_for,
    sections_for,
)
from pipelines.rfp_intake.approval_checkpoint import thread_id
from pipelines.rfp_intake.approval_contract import (
    ENTRY_STATUSES,
    ApprovalError,
    Part3Rejected,
    content_hash,
    evaluation_summary,
    validate_comment,
    validate_decision,
)
from pipelines.rfp_intake.approval_graph import restart_branch, resume_branch, start_branches
from pipelines.rfp_intake.arbitration import detect_conflicts, triggers_for
from pipelines.rfp_intake.final_document import assemble_final_document
from pipelines.rfp_intake.part3_handoff import prepare_handoff
from pipelines.rfp_intake.revision import revise_section
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER, DEPARTMENTS

logger = logging.getLogger("healthcore.rfp")

SAFE_ERRORS = {
    "not_ready": "This ticket is not ready for approval.",
    "phi": "Protected information was detected. Approval cannot continue.",
    "owner": "You cannot make this decision.",
    "approver_mapping": "Approval owners are not configured.",
    "conflict": "That decision conflicts with the current draft.",
    "stale_version": "This draft changed. Review the current version.",
    "stale_checkpoint": "This draft changed. Review the current version.",
    "stale_approval": "This draft changed. Review the current version.",
    "decision": "That decision is not available.",
    "reason": "Choose a reason for this decision.",
    "comment_required": "Add a short comment for this decision.",
    "comment_length": "Use a shorter comment.",
    "justification": "Add a short comment before approving this draft.",
    "hard_block": "A hard requirement still blocks approval.",
    "resolution": "Choose one of the listed resolution actions.",
    "final_document": "The proposal document is already stored.",
    "currency": "The proposal currency does not match the client country.",
    "hash": "The approved text does not match the stored draft.",
    "approval": "Every department must approve the current draft first.",
}


class ApprovalQueueError(RuntimeError):
    def __init__(self, ticket_id: str, status: str) -> None:
        super().__init__("queue_unavailable")
        self.ticket_id = ticket_id
        self.status = status


def checkpoint_path() -> str:
    override = os.getenv("RFP_CHECKPOINT_PATH", "").strip()
    if override:
        return override
    path = Path(__file__).resolve().parents[2] / "data" / "rfp_approval_checkpoints.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    return str(path)


def _safe(reason: str) -> str:
    return SAFE_ERRORS.get(reason, "Approval could not continue.")


def _entry_ready(ticket) -> bool:
    return (
        not ticket.contains_phi
        and ticket.status in ENTRY_STATUSES
        and ticket.processing_state in {"succeeded", "failed"}
    )


def _raw_handoff(ticket_id: str) -> dict:
    ticket = require_ticket(ticket_id)
    meta = metadata_for(ticket_id)
    stored = {row.department_id: row for row in sections_for(ticket_id)}
    sections = []
    clinical_capacity = None
    proposed_population = None
    for department_id in DEPARTMENT_ORDER:
        row = stored.get(department_id)
        if row is None:
            continue
        latest = latest_version(ticket_id, department_id)
        blob = row.evaluation_results or {}
        if latest is None:
            draft = row.draft_content or ""
            evaluation = blob.get("latest") or {}
            version = 1
            digest = None
        else:
            draft = latest.draft_content
            evaluation = latest.evaluation or {}
            version = latest.version
            digest = latest.content_hash
            if department_id == "clinical":
                clinical_capacity = latest.clinical_capacity
            if latest.proposed_population is not None:
                proposed_population = latest.proposed_population
        sections.append(
            {
                "department_id": department_id,
                "owner": row.owner_name,
                "draft_content": draft,
                "evaluation": evaluation,
                "attempts_used": int(blob.get("attempts_used") or 1),
                "disposition": blob.get("generation_status") or "passed",
                "contains_phi": bool(row.contains_phi),
                "content_version": version,
                "content_hash": digest,
            }
        )
    return {
        "ticket_id": ticket.ticket_id,
        "rfp_id": ticket.rfp_id,
        "status": ticket.status,
        "processing_state": "succeeded",
        "client_name": None if meta is None else meta.client_name,
        "client_country": None if meta is None else meta.client_country,
        "currency": None if meta is None else meta.currency,
        "program_type": None if meta is None else meta.program_type,
        "covered_population": None if meta is None else meta.covered_population,
        "clinical_capacity": clinical_capacity,
        "proposed_population": proposed_population,
        "contains_phi": bool(ticket.contains_phi),
        "approvers": approver_map(),
        "sections": sections,
        "final_document_exists": final_document(ticket_id) is not None,
    }


def _status_body(ticket_id: str) -> dict:
    ticket = require_ticket(ticket_id)
    rows = approvals_for(ticket_id)
    order = {department_id: index for index, department_id in enumerate(DEPARTMENT_ORDER)}
    rows.sort(key=lambda row: order.get(row.department_id, 9))
    return {
        "ticket_id": ticket.ticket_id,
        "status": ticket.status,
        "processing_state": ticket.processing_state,
        "part2_ready": is_part2_ready(ticket.status, ticket.processing_state),
        "approvals": [{"department_id": row.department_id, "status": row.status} for row in rows],
    }


def start_approval(ticket_id: str) -> dict:
    ticket = require_ticket(ticket_id)
    if final_document(ticket_id) is not None or ticket.status == "done":
        return _status_body(ticket_id)
    if ticket.status == "waiting_for_approval" and ticket.processing_state in {"queued", "running", "retrying", "succeeded"}:
        return _status_body(ticket_id)
    if ticket.status in ENTRY_STATUSES and ticket.processing_state in {"queued", "running", "retrying"}:
        return _status_body(ticket_id)
    if not _entry_ready(ticket):
        raise TicketConflict("not_ready")
    try:
        prepare_handoff(_raw_handoff(ticket_id))
    except Part3Rejected as exc:
        raise TicketConflict(exc.reason_code) from exc
    set_progress(ticket_id, processing_state="queued")
    try:
        from app.tasks.rfp_approval import enqueue_start

        enqueue_start(ticket_id)
    except BrokerUnavailableError:
        set_progress(ticket_id, processing_state="failed")
        logger.info("rfp_approval_enqueue_failed ticket_id=%s", ticket_id)
        raise ApprovalQueueError(ticket_id, ticket.status) from None
    logger.info("rfp_approval_queued ticket_id=%s", ticket_id)
    body = _status_body(ticket_id)
    body["processing_state"] = "queued"
    return body


def _open_saver():
    return SqliteSaver.from_conn_string(checkpoint_path())


def _reviser(ticket_id: str, complete):
    def reviser(state: dict, decision: dict) -> dict:
        event = event_for(str(decision.get("event_id") or ""))
        feedback = "" if event is None or not event.comment else event.comment
        action = decision.get("resolution_action")
        if action:
            feedback = f"{feedback} Resolution action: {action}.".strip()
        packet = load_response_packet(ticket_id)
        work = next(item for item in packet["departments"] if item["department_id"] == state["department_id"])
        work = {**work, "client_country": packet.get("client_country"), "currency": packet.get("currency"), "covered_population": packet.get("covered_population"), "client_name": packet.get("client_name"), "program_type": packet.get("program_type"), "deadline": packet.get("deadline"), "budget_range": packet.get("budget_range")}
        revised = revise_section(work, feedback=feedback, complete=complete)
        version = int(state.get("content_version") or 1) + 1
        capacity = decision.get("assumed_capacity") if isinstance(decision.get("assumed_capacity"), int) else None
        proposed = decision.get("proposed_population") if isinstance(decision.get("proposed_population"), int) else None
        add_version(
            ticket_id=ticket_id,
            department_id=state["department_id"],
            version=version,
            content_hash=revised["content_hash"],
            draft_content=revised["draft_content"],
            evaluation=revised["evaluation"],
            clinical_capacity=capacity,
            proposed_population=proposed,
        )
        cases = _current_cases(ticket_id, overrides={state["department_id"]: revised["draft_content"]}, capacity=capacity, proposed=proposed)
        return {
            "content_version": version,
            "content_hash": revised["content_hash"],
            "evaluation_summary": revised["evaluation_summary"],
            "conflict_triggers": triggers_for(state["department_id"], cases),
            "privacy_blocked": bool(revised["privacy_blocked"]),
            "hard_blocked": bool(revised["evaluation_summary"].get("hard_blockers") or revised["privacy_blocked"]),
            "proposed_population": proposed,
            "assumed_capacity": capacity,
            "resolution_action": action or "",
        }

    return reviser


def _current_texts(ticket_id: str, overrides: dict[str, str] | None = None) -> list[dict]:
    overrides = overrides or {}
    raw = _raw_handoff(ticket_id)
    rows = []
    for section in raw["sections"]:
        draft = overrides.get(section["department_id"], section["draft_content"])
        rows.append({"department_id": section["department_id"], "draft_content": draft, "contains_phi": False})
    return rows


def _current_cases(ticket_id: str, overrides: dict[str, str] | None = None, capacity: int | None = None, proposed: int | None = None) -> list[dict]:
    raw = _raw_handoff(ticket_id)
    if capacity is None:
        capacity = raw.get("clinical_capacity")
    if proposed is None:
        proposed = raw.get("proposed_population")
    return detect_conflicts(
        _current_texts(ticket_id, overrides),
        country=raw.get("client_country"),
        covered_population=raw.get("covered_population"),
        clinical_capacity=capacity,
        proposed_population=proposed,
    )


def _sync_cases(ticket_id: str, views: dict[str, dict]) -> None:
    raw = _raw_handoff(ticket_id)
    cases = detect_conflicts(
        _current_texts(ticket_id),
        country=raw.get("client_country"),
        covered_population=raw.get("covered_population"),
        clinical_capacity=raw.get("clinical_capacity"),
        proposed_population=raw.get("proposed_population"),
    )
    rounds = {department_id: int(view["values"].get("arbitration_round") or 0) for department_id, view in views.items()}
    payload = []
    for case in cases:
        round_number = max((rounds.get(department_id, 0) for department_id in case["affected_departments"]), default=0)
        status = "revision_limit_reached" if round_number >= 2 else "open"
        payload.append({**case, "case_id": uuid4().hex, "round_number": round_number, "status": status})
    owners = approver_map()
    replace_cases(ticket_id, payload, user_for=lambda department_id: owners.get(department_id, {}).get("user_id", ""))


def _sync_approval(ticket_id: str, department_id: str, view: dict) -> None:
    values = view["values"]
    row = approval_for(ticket_id, department_id)
    if row is None:
        return
    row.status = values.get("status") or row.status
    row.content_version = int(values.get("content_version") or row.content_version)
    row.content_hash = values.get("content_hash") or row.content_hash
    row.checkpoint_thread_id = view["thread_id"]
    row.checkpoint_id = view.get("checkpoint_id") or ""
    row.revision_rounds = int(values.get("revision_round") or 0)
    row.version = int(values.get("approval_version") or row.version)
    if values.get("decision_actor_id"):
        row.decision_by_user_id = values.get("decision_actor_id")
    if values.get("decision_reason_code"):
        row.decision_reason_code = values.get("decision_reason_code")
    if values.get("decided_at"):
        row.decided_at = datetime.fromisoformat(values["decided_at"])
    save_approval(row)
    add_traces(
        ticket_id,
        ticket_id,
        list(values.get("trace") or []),
        thread_id=view["thread_id"],
        checkpoint_id=view.get("checkpoint_id") or "",
    )


def _complete(system: str, user: str) -> dict:
    from pipelines.rfp_intake.llm import live_complete

    return live_complete(system, user)


def run_start(ticket_id: str) -> dict:
    ticket = require_ticket(ticket_id)
    if final_document(ticket_id) is not None:
        return _status_body(ticket_id)
    if ticket.status not in ENTRY_STATUSES | {"waiting_for_approval"}:
        raise Part3Rejected("not_ready")
    set_progress(ticket_id, processing_state="running")
    raw = _raw_handoff(ticket_id)
    raw["final_document_exists"] = False
    raw["processing_state"] = "succeeded"
    if raw["status"] not in ENTRY_STATUSES:
        raw["status"] = "under_evaluation"
    prepared = prepare_handoff(raw)
    existing = {row.department_id: row for row in approvals_for(ticket_id)}
    for section in prepared["sections"]:
        if latest_version(ticket_id, section["department_id"]) is None:
            add_version(
                ticket_id=ticket_id,
                department_id=section["department_id"],
                version=1,
                content_hash=section["content_hash"],
                draft_content=section["draft_content"],
                evaluation=section["evaluation_summary"],
            )
        if section["department_id"] not in existing:
            owner = prepared["approvers"][section["department_id"]]
            save_approval(
                RfpDepartmentApproval(
                    approval_id=uuid4().hex,
                    ticket_id=ticket_id,
                    department_id=section["department_id"],
                    expected_approver_user_id=owner["user_id"],
                    expected_approver_name=owner["display_name"],
                    status="pending",
                    content_version=section["content_version"],
                    content_hash=section["content_hash"],
                    checkpoint_thread_id=thread_id(ticket_id, section["department_id"]),
                    max_revision_rounds=2,
                )
            )
    graph_sections = []
    for section in prepared["sections"]:
        row = approval_for(ticket_id, section["department_id"])
        graph_sections.append({**section, "approval_id": None if row is None else row.approval_id, "owner_user_id": section["owner_user_id"], "owner": section["owner"]})
    with _open_saver() as saver:
        views = start_branches({**prepared, "sections": graph_sections}, saver, _reviser(ticket_id, _complete))
    for department_id, view in views.items():
        _sync_approval(ticket_id, department_id, view)
    _sync_cases(ticket_id, views)
    set_progress(ticket_id, processing_state="succeeded", status="waiting_for_approval")
    logger.info("rfp_approval_waiting ticket_id=%s", ticket_id)
    return _status_body(ticket_id)


def submit_decision(ticket_id: str, department_id: str, user: dict, body: dict) -> dict:
    if department_id not in DEPARTMENTS:
        raise TicketConflict("department")
    ticket = require_ticket(ticket_id)
    if ticket.status != "waiting_for_approval":
        raise TicketConflict("not_ready")
    row = approval_for(ticket_id, department_id)
    if row is None:
        raise TicketNotFound(ticket_id)
    actor_id = str(user["id"])
    decision = {
        "event_id": uuid4().hex,
        "decision": body.get("decision"),
        "content_version": body.get("content_version"),
        "content_hash": row.content_hash,
        "actor_id": actor_id,
        "reason_code": body.get("reason_code"),
        "comment": body.get("comment"),
        "checkpoint_id": body.get("checkpoint_id") or row.checkpoint_id,
        "approval_version": body.get("approval_version") or row.version,
        "resolution_action": body.get("resolution_action"),
        "proposed_population": body.get("proposed_population"),
        "assumed_capacity": body.get("assumed_capacity"),
    }
    if body.get("content_version") != row.content_version or (
        body.get("content_hash") not in (None, row.content_hash)
    ):
        raise ApprovalError("stale_version")
    decision["content_hash"] = row.content_hash
    if row.status == "approved" and decision["decision"] == "approve":
        return _decision_body(ticket, row)
    if row.status == "approved":
        raise ApprovalError("conflict")
    state = _decision_state(row)
    if decision["decision"] == "approve" and not (state.get("evaluation_summary") or {}).get("overall_pass"):
        validate_comment(decision.get("comment"), required=True)
        decision["advisory_justified"] = True
    try:
        validate_decision(state, decision)
    except ApprovalError:
        raise
    comment = validate_comment(decision.get("comment"), required=decision["decision"] in {"reject", "request_changes"})
    add_event(
        RfpApprovalEvent(
            event_id=decision["event_id"],
            approval_id=row.approval_id,
            ticket_id=ticket_id,
            department_id=department_id,
            event_type=decision["decision"],
            actor_type="human",
            actor_id=actor_id,
            reason_code=decision.get("reason_code"),
            comment=comment or None,
            content_version=row.content_version,
            content_hash=row.content_hash,
            resolution_action=decision.get("resolution_action"),
            proposed_population=decision.get("proposed_population") if isinstance(decision.get("proposed_population"), int) else None,
            assumed_capacity=decision.get("assumed_capacity") if isinstance(decision.get("assumed_capacity"), int) else None,
        )
    )
    set_progress(ticket_id, processing_state="queued")
    try:
        from app.tasks.rfp_approval import enqueue_resume

        enqueue_resume(ticket_id, department_id, decision["event_id"])
    except BrokerUnavailableError:
        set_progress(ticket_id, processing_state="failed")
        raise ApprovalQueueError(ticket_id, ticket.status) from None
    ticket = require_ticket(ticket_id)
    return {
        "ticket_id": ticket_id,
        "department_id": department_id,
        "status": row.status,
        "processing_state": "queued",
        "content_version": row.content_version,
    }


def _decision_state(row: RfpDepartmentApproval) -> dict:
    latest = latest_version(row.ticket_id, row.department_id)
    evaluation = {} if latest is None else latest.evaluation or {}
    summary = evaluation if "hard_blockers" in evaluation else evaluation_summary(evaluation)
    cases = cases_for(row.ticket_id)
    triggers = [case.trigger_id for case in cases if row.department_id in (case.affected_departments or []) and case.status == "open"]
    hard = bool(summary.get("hard_blockers") or triggers or summary.get("contains_phi"))
    if row.status == "blocked":
        allowed: list[str] = []
    elif row.status == "rejected":
        allowed = ["request_changes"]
    elif row.status == "approved":
        allowed = ["approve"]
    elif hard:
        allowed = ["reject", "request_changes"]
    else:
        allowed = ["approve", "reject", "request_changes"]
    return {
        "owner_user_id": row.expected_approver_user_id,
        "content_version": row.content_version,
        "content_hash": row.content_hash,
        "checkpoint_id": row.checkpoint_id,
        "approval_version": row.version,
        "allowed_decisions": allowed,
        "evaluation_summary": summary,
        "hard_blocked": bool(summary.get("hard_blockers") or summary.get("contains_phi")),
        "privacy_blocked": bool(summary.get("contains_phi")),
        "conflict_triggers": triggers,
        "department_id": row.department_id,
        "status": row.status,
    }


def _decision_body(ticket, row: RfpDepartmentApproval) -> dict:
    return {
        "ticket_id": ticket.ticket_id,
        "department_id": row.department_id,
        "status": row.status,
        "processing_state": ticket.processing_state,
        "content_version": row.content_version,
    }


def _restart_section(ticket_id: str, row: RfpDepartmentApproval, cases: list[dict]) -> dict:
    latest = latest_version(ticket_id, row.department_id)
    evaluation = {} if latest is None else latest.evaluation or {}
    summary = evaluation if "hard_blockers" in evaluation else evaluation_summary(evaluation)
    return {
        "department_id": row.department_id,
        "approval_id": row.approval_id,
        "owner_user_id": row.expected_approver_user_id,
        "owner": row.expected_approver_name,
        "content_version": 1 if latest is None else latest.version,
        "content_hash": row.content_hash if latest is None else latest.content_hash,
        "evaluation_summary": summary,
        "revision_round": row.revision_rounds,
        "approval_version": row.version,
        "conflict_triggers": triggers_for(row.department_id, cases),
        "privacy_blocked": bool(summary.get("contains_phi")),
        "proposed_population": None if latest is None else latest.proposed_population,
        "assumed_capacity": None if latest is None else latest.clinical_capacity,
    }


def _revise_named_department(ticket_id: str, department_id: str, event: RfpApprovalEvent) -> None:
    packet = load_response_packet(ticket_id)
    work = next(item for item in packet["departments"] if item["department_id"] == department_id)
    work = {
        **work,
        "client_country": packet.get("client_country"),
        "currency": packet.get("currency"),
        "covered_population": packet.get("covered_population"),
        "client_name": packet.get("client_name"),
        "program_type": packet.get("program_type"),
        "deadline": packet.get("deadline"),
        "budget_range": packet.get("budget_range"),
    }
    revised = revise_section(work, feedback=f"Resolution action: {event.resolution_action}.", complete=_complete)
    current = latest_version(ticket_id, department_id)
    add_version(
        ticket_id=ticket_id,
        department_id=department_id,
        version=(1 if current is None else current.version) + 1,
        content_hash=revised["content_hash"],
        draft_content=revised["draft_content"],
        evaluation=revised["evaluation_summary"],
        clinical_capacity=event.assumed_capacity if isinstance(event.assumed_capacity, int) else None,
        proposed_population=event.proposed_population if isinstance(event.proposed_population, int) else None,
    )


def _refresh_affected(ticket_id: str, source_id: str, event: RfpApprovalEvent, saver, reviser) -> dict[str, dict]:
    """Revise the department named by a capacity action and reopen any approved branch the new conflict touches."""

    action_targets = {
        "reduce_proposed_population": "revenue",
        "add_capacity_assumption": "clinical",
    }
    target = action_targets.get(event.resolution_action or "")
    revised_targets: set[str] = set()
    if target and target != source_id:
        _revise_named_department(ticket_id, target, event)
        revised_targets.add(target)
    cases = _current_cases(
        ticket_id,
        capacity=event.assumed_capacity if isinstance(event.assumed_capacity, int) else None,
        proposed=event.proposed_population if isinstance(event.proposed_population, int) else None,
    )
    affected: list[str] = []
    for case in cases:
        for department_id in case["affected_departments"]:
            if department_id != source_id and department_id not in affected:
                affected.append(department_id)
    extra: dict[str, dict] = {}
    for department_id in affected:
        row = approval_for(ticket_id, department_id)
        if row is None or row.status == "blocked":
            continue
        if department_id not in revised_targets and row.status != "approved":
            continue
        view = restart_branch(_restart_section(ticket_id, row, cases), ticket_id, saver, reviser)
        _sync_approval(ticket_id, department_id, view)
        extra[department_id] = view
    return extra


def run_resume(ticket_id: str, department_id: str, approval_event_id: str) -> dict:
    event = event_for(approval_event_id)
    row = approval_for(ticket_id, department_id)
    if event is None or row is None or event.ticket_id != ticket_id:
        raise Part3Rejected("event")
    set_progress(ticket_id, processing_state="running")
    decision = {
        "event_id": event.event_id,
        "decision": event.event_type,
        "content_version": event.content_version,
        "content_hash": event.content_hash,
        "actor_id": event.actor_id,
        "reason_code": event.reason_code,
        "comment": event.comment,
        "checkpoint_id": row.checkpoint_id,
        "approval_version": row.version,
        "resolution_action": event.resolution_action,
        "proposed_population": event.proposed_population,
        "assumed_capacity": event.assumed_capacity,
        "advisory_justified": bool(event.comment) and event.event_type == "approve",
    }
    reviser = _reviser(ticket_id, _complete)
    with _open_saver() as saver:
        view = resume_branch(ticket_id, department_id, decision, saver, reviser)
        _sync_approval(ticket_id, department_id, view)
        extra = _refresh_affected(ticket_id, department_id, event, saver, reviser)
    views = {department_id: view, **extra}
    for other in approvals_for(ticket_id):
        if other.department_id == department_id or other.department_id in extra:
            continue
        views[other.department_id] = {"values": {"arbitration_round": other.revision_rounds}, "thread_id": other.checkpoint_thread_id, "checkpoint_id": other.checkpoint_id}
    _sync_cases(ticket_id, views)
    _finalize_if_ready(ticket_id)
    set_progress(ticket_id, processing_state="succeeded")
    logger.info("rfp_approval_resumed ticket_id=%s department_id=%s", ticket_id, department_id)
    return _status_body(ticket_id)


def _finalize_if_ready(ticket_id: str) -> None:
    rows = approvals_for(ticket_id)
    if len(rows) != 3 or any(row.status != "approved" for row in rows):
        return
    if any(case.status == "open" for case in cases_for(ticket_id)):
        return
    run_finalize(ticket_id)


def run_finalize(ticket_id: str) -> dict:
    existing = final_document(ticket_id)
    raw = _raw_handoff(ticket_id)
    if existing is not None:
        set_progress(ticket_id, processing_state="succeeded", status="done")
        return _status_body(ticket_id)
    approvals = {row.department_id: row for row in approvals_for(ticket_id)}
    sections = []
    for section in raw["sections"]:
        row = approvals.get(section["department_id"])
        latest = latest_version(ticket_id, section["department_id"])
        draft = section["draft_content"] if latest is None else latest.draft_content
        digest = content_hash(draft)
        sections.append(
            {
                "department_id": section["department_id"],
                "draft_content": draft,
                "content_hash": digest,
                "content_version": None if latest is None else latest.version,
                "status": None if row is None else row.status,
                "contains_phi": bool(section.get("contains_phi")),
            }
        )
        if row is None or row.content_hash != digest or row.status != "approved":
            raise Part3Rejected("approval")
    generated_at = datetime.now(timezone.utc)
    document = assemble_final_document(
        client_name=raw.get("client_name"),
        program_type=raw.get("program_type"),
        country=raw.get("client_country"),
        currency=raw.get("currency"),
        sections=sections,
        generated_at=generated_at.isoformat(),
    )
    document["final_document_id"] = uuid4().hex
    store_final_document(ticket_id, document, generated_at)
    logger.info("rfp_approval_done ticket_id=%s", ticket_id)
    return _status_body(ticket_id)


def approval_views(ticket_id: str, actor_id: str) -> tuple[list[dict], bool, dict | None]:
    rows = {row.department_id: row for row in approvals_for(ticket_id)}
    case_rows = cases_for(ticket_id)
    views = []
    for department_id in DEPARTMENT_ORDER:
        row = rows.get(department_id)
        if row is None:
            continue
        state = _decision_state(row)
        conflicts = []
        for case in case_rows:
            if department_id not in (case.affected_departments or []) and case.arbiter_department_id != department_id:
                continue
            if case.status == "resolved":
                continue
            conflicts.append(
                {
                    "trigger_id": case.trigger_id,
                    "arbiter_name": DEPARTMENTS[case.arbiter_department_id]["owner"],
                    "arbiter_department_id": case.arbiter_department_id,
                    "affected_departments": list(case.affected_departments or []),
                    "allowed_actions": ["request_changes"] if case.trigger_id != "capacity-vs-population" else ["reduce_proposed_population", "add_capacity_assumption"],
                    "round_number": case.round_number,
                    "status": case.status,
                    "can_resolve": actor_id == row.expected_approver_user_id and case.arbiter_department_id == department_id and case.status == "open",
                }
            )
        allowed = list(state["allowed_decisions"])
        views.append(
            {
                "department_id": department_id,
                "status": row.status,
                "owner_name": row.expected_approver_name,
                "content_version": row.content_version,
                "revision_rounds": row.revision_rounds,
                "can_decide": actor_id == row.expected_approver_user_id and bool(allowed) and row.status != "approved",
                "allowed_decisions": allowed if actor_id == row.expected_approver_user_id else [],
                "hard_blocked": bool(state["hard_blocked"] or state["conflict_triggers"]),
                "evaluation_summary": {
                    "overall_pass": bool((state.get("evaluation_summary") or {}).get("overall_pass")),
                    "hard_blockers": list((state.get("evaluation_summary") or {}).get("hard_blockers") or []),
                    "disposition": (state.get("evaluation_summary") or {}).get("disposition") or "",
                },
                "conflicts": conflicts,
            }
        )
    ready = bool(views) and all(item["status"] == "approved" for item in views) and not any(
        case.status == "open" for case in case_rows
    )
    stored = final_document(ticket_id)
    meta = None
    if stored is not None:
        meta = {
            "final_document_id": stored.final_document_id,
            "currency": stored.currency,
            "generated_at": stored.generated_at,
            "available": True,
        }
    return views, ready and stored is not None, meta


def current_draft(ticket_id: str, department_id: str, fallback: str | None) -> str | None:
    latest = latest_version(ticket_id, department_id)
    if latest is None:
        return fallback
    return latest.draft_content


def trace_payload(ticket_id: str) -> dict:
    require_ticket(ticket_id)
    return {
        "ticket_id": ticket_id,
        "events": [
            {
                "sequence": row.sequence,
                "node_name": row.node_name,
                "status": row.status,
                "department_id": row.department_id,
                "actor_type": row.actor_type,
                "created_at": row.created_at,
            }
            for row in traces_for(ticket_id)
        ],
    }


def document_payload(ticket_id: str) -> dict:
    ticket = require_ticket(ticket_id)
    stored = final_document(ticket_id)
    if stored is None or ticket.status != "done":
        raise TicketConflict("not_ready")
    return {
        "ticket_id": ticket_id,
        "final_document_id": stored.final_document_id,
        "currency": stored.currency,
        "rendered_markdown": stored.rendered_markdown,
        "content_hash": stored.content_hash,
        "generated_at": stored.generated_at,
    }


def public_error(exc: Exception) -> str:
    reason = getattr(exc, "reason_code", None) or "not_ready"
    return _safe(str(reason))
