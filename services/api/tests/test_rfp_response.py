"""Part 2 trigger, history, and worker boundaries."""

from __future__ import annotations

import pytest
from celery.exceptions import Retry

from app.celery_app import BrokerUnavailableError
from app.rfp.repository import (
    claim_response,
    create_ticket,
    get_ticket,
    is_part2_ready,
    persist_completion,
    persist_response,
    sections_for,
)
from app.rfp.schemas import SAFE_MESSAGES
from app.tasks.rfp_response import run_rfp_response
from pipelines.rfp_intake.schemas import DEPARTMENTS
from tests.helpers import auth_header, client, reset_auth_db, reset_inventory_db


def _seed(ticket_id: str = "ticket-r") -> str:
    reset_inventory_db()
    create_ticket(ticket_id=ticket_id, raw_pdf_path=f"data/raw/{ticket_id}.pdf", created_by_user_id="4")
    metadata = {
        "client_name": "Meridian",
        "client_country": "US",
        "program_type": "occupational_health",
        "covered_population": 800,
        "deadline": "2026-08-23",
        "budget_range": None,
        "departments_needed": ["revenue", "clinical", "compliance"],
        "currency": "USD",
    }
    departments = [
        {
            "department_id": department_id,
            "key_aspects": [f"{department_id} fact"],
            "open_questions": ["What is missing?"],
            "source_references": [],
        }
        for department_id in ("revenue", "clinical", "compliance")
    ]
    persist_completion(
        ticket_id,
        rfp_id="rfp-r",
        metadata=metadata,
        readability={"flesch_reading_ease": 50, "metric_status": "ok"},
        departments=departments,
        handoff={"contains_phi": False},
        confidence=0.9,
    )
    return ticket_id


def _section(department_id: str, draft: str = "A safe draft with known facts only.") -> dict:
    return {
        "department_id": department_id,
        "owner": DEPARTMENTS[department_id]["owner"],
        "draft_content": draft,
        "evaluation": {"overall_pass": True, "feedback_for_generator": "", "attempt_number": 1},
        "attempts_used": 1,
        "disposition": "passed",
        "contains_phi": False,
        "history": [{"overall_pass": True, "feedback_for_generator": "", "attempt_number": 1}],
    }


def test_start_returns_202_and_publishes_only_the_ticket_id(monkeypatch) -> None:
    reset_auth_db()
    ticket_id = _seed()
    headers = auth_header()
    seen: list[str] = []

    def enqueue(value: str) -> str:
        seen.append(value)
        return "task-r"

    monkeypatch.setattr("app.tasks.rfp_response.enqueue_rfp_response", enqueue)
    response = client.post(f"/rfp/tickets/{ticket_id}/response-generation", headers=headers)
    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "drafting"
    assert body["processing_state"] == "queued"
    assert body["part2_ready"] is False
    assert seen == [ticket_id]
    again = client.post(f"/rfp/tickets/{ticket_id}/response-generation", headers=headers)
    assert again.status_code == 202
    assert seen == [ticket_id]


def test_discarded_and_phi_tickets_do_not_start(monkeypatch) -> None:
    reset_auth_db()
    ticket_id = _seed()
    headers = auth_header()
    monkeypatch.setattr("app.tasks.rfp_response.enqueue_rfp_response", lambda _ticket_id: "task-r")
    from sqlmodel import Session

    from app.database import get_engine
    from app.rfp.models import RfpTicket

    with Session(get_engine()) as session:
        row = session.get(RfpTicket, ticket_id)
        assert row is not None
        row.status = "discarded"
        session.add(row)
        session.commit()
    assert client.post(f"/rfp/tickets/{ticket_id}/response-generation", headers=headers).status_code == 409
    other = _seed("ticket-phi")
    with Session(get_engine()) as session:
        row = session.get(RfpTicket, other)
        assert row is not None
        row.contains_phi = True
        session.add(row)
        session.commit()
    assert client.post(f"/rfp/tickets/{other}/response-generation", headers=headers).status_code == 409


def test_broker_failure_stays_visible() -> None:
    reset_auth_db()
    ticket_id = _seed()
    headers = auth_header()

    def enqueue(_ticket_id: str) -> str:
        raise BrokerUnavailableError("down")

    from app.tasks import rfp_response

    original = rfp_response.enqueue_rfp_response
    rfp_response.enqueue_rfp_response = enqueue
    try:
        response = client.post(f"/rfp/tickets/{ticket_id}/response-generation", headers=headers)
    finally:
        rfp_response.enqueue_rfp_response = original
    assert response.status_code == 503
    ticket = get_ticket(ticket_id)
    assert ticket is not None
    assert ticket.processing_state == "failed"
    assert is_part2_ready(ticket.status, ticket.processing_state) is False
    detail = client.get(f"/rfp/tickets/{ticket_id}", headers=headers).json()
    assert detail["message"] == SAFE_MESSAGES["response_failed"]
    assert "Traceback" not in detail["message"]


def test_passed_section_is_kept_and_rollback_is_not_ready() -> None:
    ticket_id = _seed()
    claim_response(ticket_id)
    first = [_section(department_id) for department_id in ("revenue", "clinical", "compliance")]
    first[0]["draft_content"] = "Revenue stays."
    assert persist_response(ticket_id, first, max_attempts=3) == "under_evaluation"
    ticket = get_ticket(ticket_id)
    assert ticket is not None
    assert is_part2_ready(ticket.status, ticket.processing_state) is True
    assert ticket.outcome_reason_code is None
    replacement = [_section(department_id, "Changed.") for department_id in ("revenue", "clinical", "compliance")]
    persist_response(ticket_id, replacement, max_attempts=3)
    revenue = next(row for row in sections_for(ticket_id) if row.department_id == "revenue")
    assert revenue.draft_content == "Revenue stays."
    claim_ticket = _seed("ticket-roll")
    claim_response(claim_ticket)
    broken = [_section("revenue"), _section("clinical")]
    with pytest.raises(Exception):
        persist_response(claim_ticket, broken, max_attempts=3)
    rolled = get_ticket(claim_ticket)
    assert rolled is not None
    assert rolled.processing_state != "succeeded"


def test_worker_needs_human_review_is_success(monkeypatch) -> None:
    ticket_id = _seed("ticket-task")
    claim_response(ticket_id)

    def fake_run(_packet, _complete, max_attempts: int = 3):
        del max_attempts
        sections = [_section(department_id) for department_id in ("revenue", "clinical", "compliance")]
        sections[0]["disposition"] = "needs_human_review"
        sections[0]["evaluation"] = {"overall_pass": False, "feedback_for_generator": "Add revenue-1.", "attempt_number": 3}
        sections[0]["attempts_used"] = 3
        return {"sections": sections}

    monkeypatch.setattr("app.tasks.rfp_response.run_response", fake_run)
    run_rfp_response.push_request(id="task-review", retries=0)
    try:
        result = run_rfp_response.run(ticket_id)
    finally:
        run_rfp_response.pop_request()
    assert result["status"] == "needs_human_review"
    ticket = get_ticket(ticket_id)
    assert ticket is not None
    assert ticket.processing_state == "succeeded"


def test_worker_retry_uses_the_same_ticket(monkeypatch) -> None:
    ticket_id = _seed("ticket-retry")
    claim_response(ticket_id)

    def explode(_packet, _complete, max_attempts: int = 3):
        del max_attempts
        raise TimeoutError("slow")

    def fake_retry(exc=None, countdown=None, **_kwargs):
        raise Retry(exc=exc, when=countdown)

    monkeypatch.setattr("app.tasks.rfp_response.run_response", explode)
    monkeypatch.setattr(run_rfp_response, "retry", fake_retry)
    run_rfp_response.push_request(id="task-retry", retries=0)
    try:
        with pytest.raises(Retry):
            run_rfp_response.run(ticket_id)
    finally:
        run_rfp_response.pop_request()
    ticket = get_ticket(ticket_id)
    assert ticket is not None
    assert ticket.ticket_id == ticket_id
    assert ticket.processing_state == "retrying"
    assert ticket.outcome_reason_code is None
