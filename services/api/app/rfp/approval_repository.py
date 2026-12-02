"""Part 3 rows. Existing ticket and department columns stay unchanged."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, select

from app.auth.service import get_user_by_id
from app.database import get_engine
from app.rfp.models import (
    RfpApprovalEvent,
    RfpApproverAssignment,
    RfpArbitrationCase,
    RfpContentVersion,
    RfpDepartmentApproval,
    RfpFinalDocument,
    RfpTicket,
    RfpWorkflowTrace,
    utcnow,
)
from app.rfp.repository import TicketNotFound, get_ticket
from pipelines.rfp_intake.approval_contract import Part3Rejected, expected_owner, require_owner_map
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER


def _session() -> Session:
    return Session(get_engine())


def configure_approvers(mappings: dict[str, str]) -> None:
    """Point each fixed department at an existing TinyDB user id.

    Local setup uses three active staff ids. Passwords and emails are not stored here.
    The display name stays the briefing name. A missing or duplicate id is refused.
    """

    payload = {
        department_id: {
            "user_id": user_id,
            "display_name": expected_owner(department_id),
            "active": True,
        }
        for department_id, user_id in mappings.items()
    }
    cleaned = require_owner_map(payload)
    for item in cleaned.values():
        user = get_user_by_id(int(item["user_id"]))
        if user is None or not user.get("is_active", True):
            raise Part3Rejected("approver_mapping")
    with _session() as session:
        for department_id in DEPARTMENT_ORDER:
            current = session.get(RfpApproverAssignment, department_id)
            item = cleaned[department_id]
            if current is None:
                current = RfpApproverAssignment(department_id=department_id, expected_user_id=item["user_id"], display_name=item["display_name"])
            current.expected_user_id = item["user_id"]
            current.display_name = item["display_name"]
            current.active = True
            current.configured_at = utcnow()
            session.add(current)
        session.commit()


def approver_map() -> dict[str, dict[str, str]]:
    with _session() as session:
        rows = session.exec(select(RfpApproverAssignment).where(RfpApproverAssignment.active == True)).all()  # noqa: E712
    return {
        row.department_id: {"user_id": row.expected_user_id, "display_name": row.display_name, "active": True}
        for row in rows
    }


def latest_version(ticket_id: str, department_id: str) -> RfpContentVersion | None:
    with _session() as session:
        row = session.exec(
            select(RfpContentVersion)
            .where(RfpContentVersion.ticket_id == ticket_id)
            .where(RfpContentVersion.department_id == department_id)
            .order_by(RfpContentVersion.version.desc())
        ).first()
        if row is not None:
            session.expunge(row)
        return row


def versions_for(ticket_id: str) -> list[RfpContentVersion]:
    with _session() as session:
        rows = session.exec(select(RfpContentVersion).where(RfpContentVersion.ticket_id == ticket_id)).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def add_version(
    *,
    ticket_id: str,
    department_id: str,
    version: int,
    content_hash: str,
    draft_content: str,
    evaluation: dict,
    clinical_capacity: int | None = None,
    proposed_population: int | None = None,
) -> RfpContentVersion:
    with _session() as session:
        existing = session.exec(
            select(RfpContentVersion)
            .where(RfpContentVersion.ticket_id == ticket_id)
            .where(RfpContentVersion.department_id == department_id)
            .where(RfpContentVersion.version == version)
        ).first()
        if existing is not None and existing.content_hash == content_hash:
            session.expunge(existing)
            return existing
        row = RfpContentVersion(
            ticket_id=ticket_id,
            department_id=department_id,
            version=version,
            content_hash=content_hash,
            draft_content=draft_content,
            evaluation=evaluation,
            clinical_capacity=clinical_capacity,
            proposed_population=proposed_population,
        )
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def approvals_for(ticket_id: str) -> list[RfpDepartmentApproval]:
    with _session() as session:
        rows = session.exec(select(RfpDepartmentApproval).where(RfpDepartmentApproval.ticket_id == ticket_id)).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def approval_for(ticket_id: str, department_id: str) -> RfpDepartmentApproval | None:
    with _session() as session:
        row = session.exec(
            select(RfpDepartmentApproval)
            .where(RfpDepartmentApproval.ticket_id == ticket_id)
            .where(RfpDepartmentApproval.department_id == department_id)
        ).first()
        if row is not None:
            session.expunge(row)
        return row


def save_approval(row: RfpDepartmentApproval) -> RfpDepartmentApproval:
    with _session() as session:
        current = session.get(RfpDepartmentApproval, row.approval_id)
        if current is None:
            session.add(row)
        else:
            data = row.model_dump()
            for key, value in data.items():
                setattr(current, key, value)
            current.updated_at = utcnow()
            session.add(current)
            row = current
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def add_event(row: RfpApprovalEvent) -> RfpApprovalEvent:
    with _session() as session:
        current = session.get(RfpApprovalEvent, row.event_id)
        if current is not None:
            session.expunge(current)
            return current
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def event_for(event_id: str) -> RfpApprovalEvent | None:
    with _session() as session:
        row = session.get(RfpApprovalEvent, event_id)
        if row is not None:
            session.expunge(row)
        return row


def events_for(ticket_id: str) -> list[RfpApprovalEvent]:
    with _session() as session:
        rows = session.exec(select(RfpApprovalEvent).where(RfpApprovalEvent.ticket_id == ticket_id)).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def replace_cases(ticket_id: str, cases: list[dict], *, user_for) -> None:
    with _session() as session:
        current = session.exec(select(RfpArbitrationCase).where(RfpArbitrationCase.ticket_id == ticket_id)).all()
        by_trigger = {row.trigger_id: row for row in current}
        seen = set()
        for case in cases:
            seen.add(case["trigger_id"])
            row = by_trigger.get(case["trigger_id"])
            if row is None:
                row = RfpArbitrationCase(
                    case_id=case["case_id"],
                    ticket_id=ticket_id,
                    trigger_id=case["trigger_id"],
                    affected_departments=list(case["affected_departments"]),
                    arbiter_department_id=case["arbiter_department_id"],
                    arbiter_user_id=user_for(case["arbiter_department_id"]),
                    status=case.get("status") or "open",
                    round_number=int(case.get("round_number") or 0),
                    max_rounds=2,
                )
            row.affected_departments = list(case["affected_departments"])
            row.status = case.get("status") or row.status
            row.round_number = int(case.get("round_number") or row.round_number)
            row.resolution_action = case.get("resolution_action")
            row.proposed_population = case.get("proposed_population")
            row.assumed_capacity = case.get("assumed_capacity")
            if row.status in {"resolved", "revision_limit_reached"}:
                row.resolved_at = row.resolved_at or utcnow()
            session.add(row)
        for row in current:
            if row.trigger_id not in seen and row.status == "open":
                row.status = "resolved"
                row.resolved_at = utcnow()
                session.add(row)
        session.commit()


def cases_for(ticket_id: str) -> list[RfpArbitrationCase]:
    with _session() as session:
        rows = session.exec(select(RfpArbitrationCase).where(RfpArbitrationCase.ticket_id == ticket_id)).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def add_traces(ticket_id: str, run_id: str, events: list[dict], *, thread_id: str, checkpoint_id: str) -> None:
    with _session() as session:
        existing = session.exec(select(RfpWorkflowTrace).where(RfpWorkflowTrace.ticket_id == ticket_id)).all()
        fingerprints = {
            (row.node_name, row.department_id, row.status, (row.input_refs or {}).get("content_hash"), (row.output_refs or {}).get("reason_code"))
            for row in existing
        }
        sequence = max((row.sequence for row in existing), default=0)
        for event in events:
            marker = (
                event.get("node_name"),
                event.get("department_id"),
                event.get("status"),
                event.get("content_hash"),
                event.get("reason_code") or "",
            )
            if marker in fingerprints:
                continue
            sequence += 1
            fingerprints.add(marker)
            created = event.get("created_at")
            stamp = datetime.fromisoformat(created) if isinstance(created, str) else utcnow()
            session.add(
                RfpWorkflowTrace(
                    event_id=f"{ticket_id}-{sequence}",
                    ticket_id=ticket_id,
                    run_id=run_id,
                    thread_id=thread_id,
                    checkpoint_id=checkpoint_id,
                    sequence=sequence,
                    node_name=event.get("node_name") or "node",
                    actor_type=event.get("actor_type") or "system",
                    actor_id=event.get("actor_id") or "",
                    department_id=event.get("department_id"),
                    input_refs={"content_version": event.get("content_version"), "content_hash": event.get("content_hash")},
                    output_refs={"status": event.get("status"), "reason_code": event.get("reason_code") or ""},
                    status=event.get("status") or "completed",
                    created_at=stamp,
                )
            )
        session.commit()


def traces_for(ticket_id: str) -> list[RfpWorkflowTrace]:
    with _session() as session:
        rows = session.exec(
            select(RfpWorkflowTrace).where(RfpWorkflowTrace.ticket_id == ticket_id).order_by(RfpWorkflowTrace.sequence)
        ).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def final_document(ticket_id: str) -> RfpFinalDocument | None:
    with _session() as session:
        row = session.exec(select(RfpFinalDocument).where(RfpFinalDocument.ticket_id == ticket_id)).first()
        if row is not None:
            session.expunge(row)
        return row


def store_final_document(ticket_id: str, document: dict, generated_at: datetime) -> RfpFinalDocument:
    with _session() as session:
        ticket = session.get(RfpTicket, ticket_id)
        if ticket is None:
            raise TicketNotFound(ticket_id)
        existing = session.exec(select(RfpFinalDocument).where(RfpFinalDocument.ticket_id == ticket_id)).first()
        if existing is not None:
            if existing.content_hash != document["content_hash"]:
                raise Part3Rejected("hash")
            ticket.status = "done"
            ticket.processing_state = "succeeded"
            ticket.updated_at = utcnow()
            session.add(ticket)
            session.commit()
            session.refresh(existing)
            session.expunge(existing)
            return existing
        row = RfpFinalDocument(
            final_document_id=document["final_document_id"],
            ticket_id=ticket_id,
            sections=document["sections"],
            currency=document["currency"],
            rendered_markdown=document["rendered_markdown"],
            content_hash=document["content_hash"],
            generated_at=generated_at,
            created_by="rfp_approval_workflow",
        )
        ticket.status = "done"
        ticket.processing_state = "succeeded"
        ticket.updated_at = utcnow()
        session.add(row)
        session.add(ticket)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise Part3Rejected("duplicate") from exc
        session.refresh(row)
        session.expunge(row)
        return row


def set_progress(ticket_id: str, *, processing_state: str, status: str | None = None) -> RfpTicket:
    with _session() as session:
        ticket = session.get(RfpTicket, ticket_id)
        if ticket is None:
            raise TicketNotFound(ticket_id)
        ticket.processing_state = processing_state
        if status is not None:
            ticket.status = status
        ticket.updated_at = utcnow()
        session.add(ticket)
        session.commit()
        session.refresh(ticket)
        session.expunge(ticket)
        return ticket


def require_ticket(ticket_id: str) -> RfpTicket:
    ticket = get_ticket(ticket_id)
    if ticket is None:
        raise TicketNotFound(ticket_id)
    return ticket
