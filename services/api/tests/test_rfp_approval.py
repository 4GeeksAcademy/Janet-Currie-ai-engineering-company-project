"""Part 3 approval API, persistence, and task boundaries."""

from __future__ import annotations

from app.celery_app import BrokerUnavailableError
from app.rfp.approval_repository import approvals_for, configure_approvers, events_for, final_document
from app.rfp.approval_service import run_resume, run_start
from app.rfp.repository import create_ticket, get_ticket, persist_completion, persist_response
from app.rfp.schemas import SAFE_MESSAGES
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER
from pipelines.rfp_intake.schemas import DEPARTMENTS
from tests.helpers import auth_header, client, login, register, reset_auth_db, reset_inventory_db


def _seed(ticket_id: str = "ticket-approve") -> str:
    reset_inventory_db()
    create_ticket(ticket_id=ticket_id, raw_pdf_path=f"data/raw/{ticket_id}.pdf", created_by_user_id="1")
    metadata = {
        "client_name": "Meridian Manufacturing, Inc.",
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
        rfp_id="rfp-approve",
        metadata=metadata,
        readability={"flesch_reading_ease": 50, "metric_status": "ok"},
        departments=departments,
        handoff={"contains_phi": False},
        confidence=0.9,
    )
    drafts = {
        "revenue": "Commercial terms use USD for the stated workforce of 800.",
        "clinical": "On-site services for the stated workforce of 800. Capacity remains an open question.",
        "compliance": "A Business Associate Agreement (BAA) is required under HIPAA.",
    }
    persist_response(
        ticket_id,
        [
            {
                "department_id": department_id,
                "owner": DEPARTMENTS[department_id]["owner"],
                "draft_content": drafts[department_id],
                "evaluation": {"overall_pass": True, "feedback_for_generator": "", "attempt_number": 1},
                "attempts_used": 1,
                "disposition": "passed",
                "contains_phi": False,
                "history": [],
            }
            for department_id in ("revenue", "clinical", "compliance")
        ],
        max_attempts=3,
    )
    return ticket_id


def _owners() -> dict[str, dict[str, str]]:
    reset_auth_db()
    people = {
        "revenue": ("tom@healthcore.example", "Tom Callahan"),
        "clinical": ("marcus@healthcore.example", "Dr. Marcus Reid"),
        "compliance": ("claire@healthcore.example", "Claire Whitfield"),
    }
    mapped = {}
    for department_id, (email, _name) in people.items():
        created = register(email=email, password="secret123")
        user_id = str(created.json()["id"])
        token = login(email=email, password="secret123").json()["access_token"]
        mapped[department_id] = {"user_id": user_id, "token": token, "email": email}
    configure_approvers({department_id: item["user_id"] for department_id, item in mapped.items()})
    return mapped


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_start_is_authenticated_and_idempotent(monkeypatch) -> None:
    ticket_id = _seed("ticket-start")
    owners = _owners()
    seen: list[str] = []

    def enqueue(value: str) -> str:
        seen.append(value)
        return "task-approve"

    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", enqueue)
    anonymous = client.post(f"/rfp/tickets/{ticket_id}/approval-workflow")
    assert anonymous.status_code == 401
    response = client.post(
        f"/rfp/tickets/{ticket_id}/approval-workflow",
        headers=_headers(owners["revenue"]["token"]),
    )
    assert response.status_code == 202
    assert response.json()["processing_state"] == "queued"
    assert seen == [ticket_id]
    again = client.post(
        f"/rfp/tickets/{ticket_id}/approval-workflow",
        headers=_headers(owners["revenue"]["token"]),
    )
    assert again.status_code == 202
    assert seen == [ticket_id]


def test_discarded_ticket_and_missing_mapping_fail_closed(monkeypatch) -> None:
    ticket_id = _seed("ticket-discarded")
    headers = auth_header()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    from sqlmodel import Session

    from app.database import get_engine
    from app.rfp.models import RfpTicket

    with Session(get_engine()) as session:
        row = session.get(RfpTicket, ticket_id)
        assert row is not None
        row.status = "discarded"
        session.add(row)
        session.commit()
    assert client.post(f"/rfp/tickets/{ticket_id}/approval-workflow", headers=headers).status_code == 409
    other = _seed("ticket-map")
    assert client.post(f"/rfp/tickets/{other}/approval-workflow", headers=headers).status_code == 409


def test_clinical_can_approve_while_revenue_stays_pending(monkeypatch) -> None:
    ticket_id = _seed("ticket-clinical")
    owners = _owners()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    monkeypatch.setattr(
        "app.tasks.rfp_approval.enqueue_resume",
        lambda ticket, department, event: "resume-task",
    )
    client.post(f"/rfp/tickets/{ticket_id}/approval-workflow", headers=_headers(owners["revenue"]["token"]))
    assert run_start(ticket_id)["status"] == "waiting_for_approval"
    detail = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["clinical"]["token"])).json()
    assert detail["message"] == SAFE_MESSAGES["waiting_for_approval"]
    clinical = next(item for item in detail["approvals"] if item["department_id"] == "clinical")
    revenue = next(item for item in detail["approvals"] if item["department_id"] == "revenue")
    assert clinical["can_decide"] is True
    assert revenue["can_decide"] is False
    denied = client.post(
        f"/rfp/tickets/{ticket_id}/approvals/clinical",
        headers=_headers(owners["revenue"]["token"]),
        json={"decision": "approve", "content_version": clinical["content_version"]},
    )
    assert denied.status_code == 403
    accepted = client.post(
        f"/rfp/tickets/{ticket_id}/approvals/clinical",
        headers=_headers(owners["clinical"]["token"]),
        json={"decision": "approve", "content_version": clinical["content_version"]},
    )
    assert accepted.status_code == 202
    event = events_for(ticket_id)[-1]
    assert event.comment is None
    run_resume(ticket_id, "clinical", event.event_id)
    after = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["revenue"]["token"])).json()
    states = {item["department_id"]: item["status"] for item in after["approvals"]}
    assert states["clinical"] == "approved"
    assert states["revenue"] == "pending"
    assert after["status"] == "waiting_for_approval"
    assert after["final_document"] is None


def test_phi_comment_is_not_stored(monkeypatch) -> None:
    ticket_id = _seed("ticket-phi-comment")
    owners = _owners()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    client.post(f"/rfp/tickets/{ticket_id}/approval-workflow", headers=_headers(owners["compliance"]["token"]))
    run_start(ticket_id)
    detail = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["compliance"]["token"])).json()
    compliance = next(item for item in detail["approvals"] if item["department_id"] == "compliance")
    before = len(events_for(ticket_id))
    response = client.post(
        f"/rfp/tickets/{ticket_id}/approvals/compliance",
        headers=_headers(owners["compliance"]["token"]),
        json={
            "decision": "reject",
            "content_version": compliance["content_version"],
            "reason_code": "privacy_or_agreement",
            "comment": f"See {PHI_PATIENT_MARKER}",
        },
    )
    assert response.status_code == 400
    assert PHI_PATIENT_MARKER not in response.text
    assert len(events_for(ticket_id)) == before


def test_resume_task_arguments_are_ids_only(monkeypatch) -> None:
    ticket_id = _seed("ticket-resume-args")
    owners = _owners()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    seen: list[tuple] = []

    def enqueue(ticket: str, department: str, event: str) -> str:
        seen.append((ticket, department, event))
        return "resume-task"

    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_resume", enqueue)
    client.post(f"/rfp/tickets/{ticket_id}/approval-workflow", headers=_headers(owners["revenue"]["token"]))
    run_start(ticket_id)
    detail = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["revenue"]["token"])).json()
    revenue = next(item for item in detail["approvals"] if item["department_id"] == "revenue")
    response = client.post(
        f"/rfp/tickets/{ticket_id}/approvals/revenue",
        headers=_headers(owners["revenue"]["token"]),
        json={
            "decision": "request_changes",
            "content_version": revenue["content_version"],
            "reason_code": "commercial_terms",
            "comment": "Keep the currency as USD.",
        },
    )
    assert response.status_code == 202
    assert seen[0][0] == ticket_id
    assert seen[0][1] == "revenue"
    assert "USD" not in "".join(seen[0])


def test_all_approvals_store_one_document(monkeypatch) -> None:
    ticket_id = _seed("ticket-final")
    owners = _owners()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_resume", lambda *_args: "resume-task")
    client.post(f"/rfp/tickets/{ticket_id}/approval-workflow", headers=_headers(owners["revenue"]["token"]))
    run_start(ticket_id)
    for department_id in ("clinical", "compliance", "revenue"):
        detail = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners[department_id]["token"])).json()
        version = next(item for item in detail["approvals"] if item["department_id"] == department_id)["content_version"]
        posted = client.post(
            f"/rfp/tickets/{ticket_id}/approvals/{department_id}",
            headers=_headers(owners[department_id]["token"]),
            json={"decision": "approve", "content_version": version},
        )
        assert posted.status_code == 202
        run_resume(ticket_id, department_id, events_for(ticket_id)[-1].event_id)
        if department_id == "clinical":
            before = len(events_for(ticket_id))
            replay = client.post(
                f"/rfp/tickets/{ticket_id}/approvals/clinical",
                headers=_headers(owners["clinical"]["token"]),
                json={"decision": "approve", "content_version": version},
            )
            assert replay.status_code == 202
            assert len(events_for(ticket_id)) == before
    stored = final_document(ticket_id)
    assert stored is not None
    assert get_ticket(ticket_id).status == "done"
    first = client.get(f"/rfp/tickets/{ticket_id}/final-document", headers=_headers(owners["revenue"]["token"]))
    assert first.status_code == 200
    body = first.json()
    assert "Currency: USD" in body["rendered_markdown"]
    assert PHI_PATIENT_MARKER not in first.text
    again = run_start(ticket_id)
    assert again["status"] == "done"
    second = client.get(f"/rfp/tickets/{ticket_id}/final-document", headers=_headers(owners["clinical"]["token"]))
    assert second.json()["content_hash"] == body["content_hash"]
    anonymous = client.get(f"/rfp/tickets/{ticket_id}/final-document")
    assert anonymous.status_code == 401
    trace = client.get(f"/rfp/tickets/{ticket_id}/workflow-trace", headers=_headers(owners["compliance"]["token"]))
    assert trace.status_code == 200
    assert trace.json()["events"]
    assert PHI_PATIENT_MARKER not in trace.text
    assert len(approvals_for(ticket_id)) == 3


def test_broker_failure_stays_retryable() -> None:
    ticket_id = _seed("ticket-broker")
    owners = _owners()

    def enqueue(_ticket_id: str) -> str:
        raise BrokerUnavailableError("down")

    from app.tasks import rfp_approval

    original = rfp_approval.enqueue_start
    rfp_approval.enqueue_start = enqueue
    try:
        response = client.post(
            f"/rfp/tickets/{ticket_id}/approval-workflow",
            headers=_headers(owners["revenue"]["token"]),
        )
    finally:
        rfp_approval.enqueue_start = original
    assert response.status_code == 503
    ticket = get_ticket(ticket_id)
    assert ticket is not None
    assert ticket.processing_state == "failed"
    assert ticket.status != "done"


def test_phi_ticket_is_refused(monkeypatch) -> None:
    ticket_id = _seed("ticket-phi-flag")
    owners = _owners()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    from sqlmodel import Session

    from app.database import get_engine
    from app.rfp.models import RfpTicket

    with Session(get_engine()) as session:
        row = session.get(RfpTicket, ticket_id)
        assert row is not None
        row.contains_phi = True
        session.add(row)
        session.commit()
    response = client.post(
        f"/rfp/tickets/{ticket_id}/approval-workflow",
        headers=_headers(owners["revenue"]["token"]),
    )
    assert response.status_code == 409
    assert PHI_PATIENT_MARKER not in response.text


def test_capacity_action_revises_clinical_and_reopens_its_approval(monkeypatch) -> None:
    ticket_id = _seed("ticket-capacity")
    owners = _owners()
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_start", lambda _ticket_id: "task")
    monkeypatch.setattr("app.tasks.rfp_approval.enqueue_resume", lambda *_args: "resume-task")

    def fake_revise(work, *, feedback, complete):
        from pipelines.rfp_intake.approval_contract import content_hash

        text = f"{work['department_id']} keeps USD and states the workforce capacity assumption."
        return {
            "department_id": work["department_id"],
            "draft_content": text,
            "content_hash": content_hash(text),
            "evaluation": {"overall_pass": True},
            "evaluation_summary": {
                "overall_pass": True,
                "hard_blockers": [],
                "disposition": "passed",
                "advisory": False,
            },
            "privacy_blocked": False,
        }

    monkeypatch.setattr("app.rfp.approval_service.revise_section", fake_revise)
    client.post(f"/rfp/tickets/{ticket_id}/approval-workflow", headers=_headers(owners["revenue"]["token"]))
    run_start(ticket_id)
    clinical = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["clinical"]["token"])).json()
    version = next(item for item in clinical["approvals"] if item["department_id"] == "clinical")["content_version"]
    posted = client.post(
        f"/rfp/tickets/{ticket_id}/approvals/clinical",
        headers=_headers(owners["clinical"]["token"]),
        json={"decision": "approve", "content_version": version},
    )
    assert posted.status_code == 202
    run_resume(ticket_id, "clinical", events_for(ticket_id)[-1].event_id)
    revenue = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["revenue"]["token"])).json()
    revenue_version = next(item for item in revenue["approvals"] if item["department_id"] == "revenue")["content_version"]
    changed = client.post(
        f"/rfp/tickets/{ticket_id}/approvals/revenue",
        headers=_headers(owners["revenue"]["token"]),
        json={
            "decision": "request_changes",
            "content_version": revenue_version,
            "reason_code": "capacity_needs_revision",
            "comment": "State the clinic capacity for the workforce.",
            "resolution_action": "add_capacity_assumption",
            "assumed_capacity": 10,
        },
    )
    assert changed.status_code == 202
    run_resume(ticket_id, "revenue", events_for(ticket_id)[-1].event_id)
    after = client.get(f"/rfp/tickets/{ticket_id}", headers=_headers(owners["clinical"]["token"])).json()
    states = {item["department_id"]: item for item in after["approvals"]}
    assert states["clinical"]["status"] == "pending"
    assert states["clinical"]["content_version"] == 2
    assert states["revenue"]["status"] == "pending"
    assert any(conflict["trigger_id"] == "capacity-vs-population" for conflict in states["revenue"]["conflicts"])
