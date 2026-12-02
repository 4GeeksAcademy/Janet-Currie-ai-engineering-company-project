"""Transactional ticket reads and guarded status changes."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.database import get_engine
from app.rfp.models import RfpDepartmentSection, RfpMetadataRecord, RfpSectionEvaluation, RfpTicket, utcnow
from pipelines.rfp_intake.guidelines import aspect_refs
from pipelines.rfp_intake.handoff import InputRejected, validate_part1, validate_part3
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER, DEPARTMENTS

ACTIVE_PROCESSING = frozenset({"queued", "running", "retrying"})


class TicketConflict(RuntimeError):
    def __init__(self, reason_code: str = "conflict") -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code


class TicketNotFound(RuntimeError):
    pass


def _session() -> Session:
    return Session(get_engine())


def _touch(row: RfpTicket) -> None:
    row.updated_at = datetime.now(timezone.utc)


def create_ticket(*, ticket_id: str, raw_pdf_path: str, created_by_user_id: str) -> RfpTicket:
    row = RfpTicket(
        ticket_id=ticket_id,
        status="analyzing",
        processing_state="queued",
        raw_pdf_path=raw_pdf_path,
        created_by_user_id=created_by_user_id,
    )
    with _session() as session:
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def get_ticket(ticket_id: str) -> RfpTicket | None:
    with _session() as session:
        row = session.get(RfpTicket, ticket_id)
        if row is not None:
            session.expunge(row)
        return row


def list_tickets(*, limit: int, offset: int) -> list[tuple[RfpTicket, RfpMetadataRecord | None]]:
    with _session() as session:
        rows = session.exec(
            select(RfpTicket).order_by(col(RfpTicket.created_at).desc()).offset(offset).limit(limit)
        ).all()
        pairs = []
        for ticket in rows:
            meta = session.exec(
                select(RfpMetadataRecord).where(RfpMetadataRecord.ticket_id == ticket.ticket_id)
            ).first()
            session.expunge(ticket)
            if meta is not None:
                session.expunge(meta)
            pairs.append((ticket, meta))
        return pairs


def attach_task(ticket_id: str, task_id: str) -> None:
    with _session() as session:
        row = session.get(RfpTicket, ticket_id)
        if row is None:
            raise TicketNotFound(ticket_id)
        row.task_id = task_id
        _touch(row)
        session.add(row)
        session.commit()


def mark_queue_failed(ticket_id: str) -> RfpTicket:
    with _session() as session:
        row = _require(session, ticket_id)
        row.processing_state = "failed"
        row.outcome_reason_code = "processing_failed"
        row.status = "analyzing"
        _touch(row)
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def mark_running(ticket_id: str) -> None:
    _set_processing(ticket_id, "running")


def mark_retrying(ticket_id: str) -> None:
    _set_processing(ticket_id, "retrying")


def _set_processing(ticket_id: str, state: str) -> None:
    with _session() as session:
        row = _require(session, ticket_id)
        if row.status == "intake_complete":
            return
        row.processing_state = state
        row.status = "analyzing"
        _touch(row)
        session.add(row)
        session.commit()


def mark_discarded(
    ticket_id: str,
    *,
    reason_code: str,
    contains_phi: bool,
    requires_compliance_review: bool,
) -> None:
    with _session() as session:
        row = _require(session, ticket_id)
        if row.status == "intake_complete":
            raise TicketConflict("complete")
        row.status = "discarded"
        row.processing_state = "succeeded"
        row.outcome_reason_code = reason_code
        row.contains_phi = contains_phi
        row.requires_compliance_review = requires_compliance_review
        row.intake_summary = None
        row.rfp_id = None
        _touch(row)
        session.add(row)
        session.commit()


def mark_failed(ticket_id: str, reason_code: str = "processing_failed") -> None:
    with _session() as session:
        row = _require(session, ticket_id)
        if row.status == "intake_complete":
            return
        row.status = "analyzing"
        row.processing_state = "failed"
        row.outcome_reason_code = reason_code
        _touch(row)
        session.add(row)
        session.commit()


def prepare_reprocess(ticket_id: str) -> RfpTicket:
    with _session() as session:
        row = _require(session, ticket_id)
        if row.status == "intake_complete" or row.processing_state in ACTIVE_PROCESSING:
            raise TicketConflict("busy")
        row.status = "analyzing"
        row.processing_state = "queued"
        row.outcome_reason_code = None
        row.contains_phi = False
        row.requires_compliance_review = False
        row.intake_summary = None
        _touch(row)
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row


def complete_intake(
    session: Session,
    ticket: RfpTicket,
    *,
    rfp_id: str,
    metadata: dict,
    readability: dict,
    departments: list[dict],
    handoff: dict,
    confidence: float | None,
) -> None:
    if ticket.status == "intake_complete":
        return
    if len(departments) != 3 or handoff is None or metadata is None:
        raise TicketConflict("incomplete")
    ids = [item["department_id"] for item in departments]
    if set(ids) != {"revenue", "clinical", "compliance"} or len(ids) != 3:
        raise TicketConflict("incomplete")
    existing = session.exec(
        select(RfpMetadataRecord).where(RfpMetadataRecord.ticket_id == ticket.ticket_id)
    ).first()
    record = existing or RfpMetadataRecord(rfp_id=rfp_id, ticket_id=ticket.ticket_id)
    record.rfp_id = existing.rfp_id if existing is not None else rfp_id
    record.client_name = metadata.get("client_name")
    record.client_country = metadata.get("client_country")
    record.program_type = metadata.get("program_type")
    record.covered_population = metadata.get("covered_population")
    record.deadline = metadata.get("deadline")
    record.budget_range = metadata.get("budget_range")
    record.departments_needed = list(metadata.get("departments_needed") or [])
    record.currency = metadata.get("currency")
    record.flesch_reading_ease = readability.get("flesch_reading_ease")
    record.flesch_kincaid_grade = readability.get("flesch_kincaid_grade")
    record.gunning_fog = readability.get("gunning_fog")
    record.word_count = readability.get("word_count")
    record.sentence_count = readability.get("sentence_count")
    record.character_count = readability.get("character_count")
    record.page_count = readability.get("page_count")
    record.metric_status = readability.get("metric_status")
    record.classification_confidence = confidence
    record.updated_at = utcnow()
    session.add(record)
    previous = session.exec(
        select(RfpDepartmentSection).where(RfpDepartmentSection.ticket_id == ticket.ticket_id)
    ).all()
    for section in previous:
        session.delete(section)
    session.flush()
    for item in departments:
        department_id = item["department_id"]
        session.add(
            RfpDepartmentSection(
                ticket_id=ticket.ticket_id,
                department_id=department_id,
                owner_name=DEPARTMENTS[department_id]["owner"],
                key_aspects=list(item.get("key_aspects") or []),
                open_questions=list(item.get("open_questions") or []),
                source_references=list(item.get("source_references") or []),
                contains_phi=False,
            )
        )
    ticket.rfp_id = record.rfp_id
    ticket.intake_summary = handoff
    ticket.status = "intake_complete"
    ticket.processing_state = "succeeded"
    ticket.outcome_reason_code = None
    ticket.contains_phi = False
    ticket.requires_compliance_review = False
    _touch(ticket)
    session.add(ticket)


def persist_completion(
    ticket_id: str,
    *,
    rfp_id: str,
    metadata: dict,
    readability: dict,
    departments: list[dict],
    handoff: dict,
    confidence: float | None,
) -> None:
    with _session() as session:
        ticket = _require(session, ticket_id)
        try:
            complete_intake(
                session,
                ticket,
                rfp_id=rfp_id,
                metadata=metadata,
                readability=readability,
                departments=departments,
                handoff=handoff,
                confidence=confidence,
            )
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise TicketConflict("duplicate") from exc


def sections_for(ticket_id: str) -> list[RfpDepartmentSection]:
    with _session() as session:
        rows = session.exec(
            select(RfpDepartmentSection).where(RfpDepartmentSection.ticket_id == ticket_id)
        ).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def metadata_for(ticket_id: str) -> RfpMetadataRecord | None:
    with _session() as session:
        row = session.exec(
            select(RfpMetadataRecord).where(RfpMetadataRecord.ticket_id == ticket_id)
        ).first()
        if row is not None:
            session.expunge(row)
        return row


PART2_BUSY = frozenset({"queued", "running", "retrying"})


def is_part2_ready(status: str, processing_state: str) -> bool:
    return processing_state == "succeeded" and status in {"under_evaluation", "needs_human_review"}


def load_response_packet(ticket_id: str) -> dict:
    ticket = get_ticket(ticket_id)
    if ticket is None:
        raise TicketNotFound(ticket_id)
    meta = metadata_for(ticket_id)
    sections = sections_for(ticket_id)
    by_id = {section.department_id: section for section in sections}
    departments = []
    for department_id in DEPARTMENT_ORDER:
        section = by_id.get(department_id)
        if section is None:
            continue
        blob = section.evaluation_results or {}
        departments.append(
            {
                "department_id": department_id,
                "owner": section.owner_name,
                "key_aspects": list(section.key_aspects or []),
                "open_questions": list(section.open_questions or []),
                "aspects": aspect_refs(department_id, list(section.key_aspects or [])),
                "generation_status": blob.get("generation_status"),
            }
        )
    return {
        "ticket_id": ticket.ticket_id,
        "rfp_id": ticket.rfp_id,
        "client_name": None if meta is None else meta.client_name,
        "client_country": None if meta is None else meta.client_country,
        "currency": None if meta is None else meta.currency,
        "program_type": None if meta is None else meta.program_type,
        "covered_population": None if meta is None else meta.covered_population,
        "deadline": None if meta is None else meta.deadline,
        "budget_range": None if meta is None else meta.budget_range,
        "contains_phi": bool(ticket.contains_phi),
        "departments": departments,
    }


def claim_response(ticket_id: str) -> tuple[RfpTicket, bool]:
    """Return the ticket and whether a new worker run should be published."""

    with _session() as session:
        row = _require(session, ticket_id)
        if is_part2_ready(row.status, row.processing_state):
            raise TicketConflict("ready")
        if row.status in {"drafting", "under_evaluation"} and row.processing_state in PART2_BUSY:
            session.expunge(row)
            return row, False
        if row.contains_phi or row.status not in {"intake_complete", "drafting", "under_evaluation"}:
            raise TicketConflict("ineligible")
        if row.status == "intake_complete":
            try:
                validate_part1(load_response_packet(ticket_id))
            except InputRejected as exc:
                raise TicketConflict("ineligible") from exc
        row.status = "drafting"
        row.processing_state = "queued"
        _touch(row)
        session.add(row)
        session.commit()
        session.refresh(row)
        session.expunge(row)
        return row, True


def mark_response_running(ticket_id: str) -> None:
    _set_response_processing(ticket_id, "running", "under_evaluation")


def mark_response_retrying(ticket_id: str) -> None:
    _set_response_processing(ticket_id, "retrying", None)


def mark_response_failed(ticket_id: str) -> None:
    with _session() as session:
        row = _require(session, ticket_id)
        if is_part2_ready(row.status, row.processing_state):
            return
        row.processing_state = "failed"
        _touch(row)
        session.add(row)
        session.commit()


def _set_response_processing(ticket_id: str, processing_state: str, status: str | None) -> None:
    with _session() as session:
        row = _require(session, ticket_id)
        if row.status not in {"drafting", "under_evaluation"}:
            return
        row.processing_state = processing_state
        if status is not None:
            row.status = status
        _touch(row)
        session.add(row)
        session.commit()


def persist_response(ticket_id: str, sections: list[dict], *, max_attempts: int) -> str:
    with _session() as session:
        ticket = _require(session, ticket_id)
        stored = session.exec(
            select(RfpDepartmentSection).where(RfpDepartmentSection.ticket_id == ticket.ticket_id)
        ).all()
        by_id = {row.department_id: row for row in stored}
        incoming = {item["department_id"]: item for item in sections}
        ordered = []
        for department_id in DEPARTMENT_ORDER:
            row = by_id.get(department_id)
            if row is None:
                raise TicketConflict("incomplete")
            current = incoming.get(department_id)
            blob = row.evaluation_results or {}
            if blob.get("generation_status") == "passed" or current is None:
                ordered.append(_stored_section(row))
                continue
            row.draft_content = current["draft_content"]
            row.contains_phi = bool(current.get("contains_phi"))
            row.evaluation_results = {
                "generation_status": current["disposition"],
                "max_generation_attempts": max_attempts,
                "last_feedback": (current.get("evaluation") or {}).get("feedback_for_generator") or "",
                "attempts_used": current["attempts_used"],
                "latest": current.get("evaluation") or {},
            }
            row.updated_at = utcnow()
            session.add(row)
            session.flush()
            existing_attempts = {
                item.attempt_number
                for item in session.exec(
                    select(RfpSectionEvaluation).where(
                        RfpSectionEvaluation.department_section_id == row.id
                    )
                ).all()
            }
            for entry in current.get("history") or []:
                attempt_number = int(entry.get("attempt_number") or current["attempts_used"])
                if attempt_number in existing_attempts:
                    continue
                session.add(
                    RfpSectionEvaluation(
                        department_section_id=row.id,
                        ticket_id=ticket.ticket_id,
                        department_id=department_id,
                        attempt_number=attempt_number,
                        evaluation=entry,
                        feedback=entry.get("feedback_for_generator") or "",
                    )
                )
            ordered.append(current)
        meta = session.exec(
            select(RfpMetadataRecord).where(RfpMetadataRecord.ticket_id == ticket.ticket_id)
        ).first()
        payload = {
            "ticket_id": ticket.ticket_id,
            "rfp_id": ticket.rfp_id,
            "client_country": None if meta is None else meta.client_country,
            "currency": None if meta is None else meta.currency,
            "part2_ready": True,
            "requires_compliance": True,
            "contains_phi": False,
            "sections": ordered,
        }
        try:
            validate_part3(payload, max_attempts=max_attempts)
        except InputRejected as exc:
            session.rollback()
            raise TicketConflict(exc.reason_code) from exc
        outcome = (
            "needs_human_review"
            if any(item.get("disposition") != "passed" for item in ordered)
            else "under_evaluation"
        )
        ticket.status = outcome
        ticket.processing_state = "succeeded"
        _touch(ticket)
        session.add(ticket)
        try:
            session.commit()
        except IntegrityError as exc:
            session.rollback()
            raise TicketConflict("duplicate") from exc
        return outcome


def section_counts(ticket_id: str) -> tuple[int, int]:
    passed = 0
    review = 0
    for section in sections_for(ticket_id):
        status = (section.evaluation_results or {}).get("generation_status")
        if status == "passed":
            passed += 1
        elif status == "needs_human_review":
            review += 1
    return passed, review


def _stored_section(row: RfpDepartmentSection) -> dict:
    blob = row.evaluation_results or {}
    return {
        "department_id": row.department_id,
        "owner": row.owner_name,
        "draft_content": row.draft_content,
        "evaluation": blob.get("latest") or {},
        "attempts_used": blob.get("attempts_used") or 1,
        "disposition": blob.get("generation_status") or "passed",
        "contains_phi": bool(row.contains_phi),
    }


def _require(session: Session, ticket_id: str) -> RfpTicket:
    row = session.get(RfpTicket, ticket_id)
    if row is None:
        raise TicketNotFound(ticket_id)
    return row
