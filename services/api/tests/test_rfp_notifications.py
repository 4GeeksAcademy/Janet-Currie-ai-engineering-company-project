"""RFP arrival journal and authenticated SSE framing."""

from __future__ import annotations

import asyncio
import logging
import os
from threading import Thread

from sqlmodel import Session, select

from app.auth.security import create_access_token, create_reset_token, hash_password
from app.auth.service import create_user
from app.database import get_engine, reset_engine
from app.main import app
from app.notifications.journal import latest_cursor, record_arrival, rows_for_replay
from app.notifications.models import RfpArrivalEvent
from app.rfp.repository import create_ticket, get_ticket, mark_discarded, mark_failed, persist_completion
from app.tasks.rfp_intake import run_rfp_intake
from pipelines.rfp_intake.service import IntakeResult
from tests.helpers import auth_header, client, reset_auth_db, reset_inventory_db

METADATA = {
    "client_name": "Westbrook Manufacturing",
    "client_country": "US",
    "program_type": "occupational_health",
    "covered_population": 800,
    "deadline": "2026-08-23",
    "budget_range": None,
    "departments_needed": ["revenue", "clinical", "compliance"],
    "currency": "USD",
}
READABILITY = {
    "flesch_reading_ease": 40.0,
    "flesch_kincaid_grade": 12.0,
    "gunning_fog": 14.0,
    "word_count": 120,
    "sentence_count": 8,
    "character_count": 700,
    "page_count": 2,
    "metric_status": "ok",
}
DEPARTMENTS = [
    {
        "department_id": department_id,
        "key_aspects": [f"{department_id} fact"],
        "open_questions": ["What is missing?"],
        "source_references": ["Scope"],
    }
    for department_id in ("revenue", "clinical", "compliance")
]
HANDOFF = {
    "ticket_id": "ticket-1",
    "rfp_id": "rfp-1",
    "contains_phi": False,
    "client_country": "US",
    "currency": "USD",
    "departments": [],
    "requires_compliance": True,
}


def _complete(ticket_id: str, rfp_id: str) -> None:
    create_ticket(ticket_id=ticket_id, raw_pdf_path=f"data/raw/{ticket_id}.pdf", created_by_user_id="4")
    persist_completion(
        ticket_id,
        rfp_id=rfp_id,
        metadata=METADATA,
        readability=READABILITY,
        departments=DEPARTMENTS,
        handoff={**HANDOFF, "ticket_id": ticket_id, "rfp_id": rfp_id},
        confidence=0.9,
    )


def _rows() -> list[RfpArrivalEvent]:
    with Session(get_engine()) as session:
        rows = session.exec(select(RfpArrivalEvent).order_by(RfpArrivalEvent.id)).all()
        for row in rows:
            session.expunge(row)
        return list(rows)


def _stream_env(loops: str) -> None:
    os.environ["NOTIFICATION_MAX_LOOPS"] = loops
    os.environ["NOTIFICATION_POLL_SECONDS"] = "0.01"
    os.environ["NOTIFICATION_HEARTBEAT_SECONDS"] = "0"
    os.environ["NOTIFICATION_RECHECK_SECONDS"] = "60"


def test_acceptance_records_one_allowlisted_arrival(caplog) -> None:
    reset_inventory_db()
    caplog.set_level(logging.INFO, logger="healthcore.notifications")
    _complete("ticket-1", "rfp-1")
    assert record_arrival("ticket-1") is True
    assert record_arrival("ticket-1") is False
    rows = _rows()
    assert len(rows) == 1
    payload = rows[0].payload
    assert payload["ticket_id"] == "ticket-1"
    assert payload["rfp_id"] == "rfp-1"
    assert payload["status"] == "analyzing"
    assert payload["client_name"] == "Westbrook Manufacturing"
    assert payload["client_country"] == "US"
    assert payload["program_type"] == "occupational_health"
    assert set(payload) <= {
        "ticket_id",
        "rfp_id",
        "status",
        "created_at",
        "client_name",
        "client_country",
        "program_type",
    }
    assert "Westbrook" not in caplog.text
    assert "patient" not in caplog.text
    ticket = get_ticket("ticket-1")
    assert ticket is not None
    assert ticket.status == "intake_complete"


def test_provisional_discard_and_failure_do_not_emit() -> None:
    reset_inventory_db()
    create_ticket(ticket_id="ticket-open", raw_pdf_path="data/raw/ticket-open.pdf", created_by_user_id="4")
    assert record_arrival("ticket-open") is False
    create_ticket(ticket_id="ticket-drop", raw_pdf_path="data/raw/ticket-drop.pdf", created_by_user_id="4")
    mark_discarded(ticket_id="ticket-drop", reason_code="not_an_rfp", contains_phi=False, requires_compliance_review=False)
    create_ticket(ticket_id="ticket-fail", raw_pdf_path="data/raw/ticket-fail.pdf", created_by_user_id="4")
    mark_failed("ticket-fail")
    assert _rows() == []


def test_worker_completion_emits_once_and_discard_does_not(monkeypatch) -> None:
    reset_inventory_db()
    create_ticket(ticket_id="ticket-task", raw_pdf_path="data/raw/ticket-task.pdf", created_by_user_id="4")

    def accepted(**_kwargs):
        return IntakeResult(
            outcome="intake_complete",
            reason_code=None,
            contains_phi=False,
            requires_compliance_review=False,
            metadata=METADATA,
            readability=READABILITY,
            departments=DEPARTMENTS,
            handoff={**HANDOFF, "ticket_id": "ticket-task", "rfp_id": "rfp-task"},
            rfp_id="rfp-task",
        )

    monkeypatch.setattr("app.tasks.rfp_intake.run_intake", accepted)
    run_rfp_intake.push_request(id="task-ok", retries=0)
    try:
        first = run_rfp_intake.run("ticket-task")
        second = run_rfp_intake.run("ticket-task")
    finally:
        run_rfp_intake.pop_request()
    assert first["status"] == "intake_complete"
    assert second["status"] == "intake_complete"
    assert len(_rows()) == 1
    assert get_ticket("ticket-task").status == "intake_complete"

    create_ticket(ticket_id="ticket-no", raw_pdf_path="data/raw/ticket-no.pdf", created_by_user_id="4")

    def discarded(**_kwargs):
        return IntakeResult(
            outcome="discarded",
            reason_code="phi_detected",
            contains_phi=True,
            requires_compliance_review=True,
        )

    monkeypatch.setattr("app.tasks.rfp_intake.run_intake", discarded)
    run_rfp_intake.push_request(id="task-phi", retries=0)
    try:
        result = run_rfp_intake.run("ticket-no")
    finally:
        run_rfp_intake.pop_request()
    assert result["status"] == "discarded"
    assert len(_rows()) == 1


def test_replay_overlap_and_restart_keep_both_viewers() -> None:
    reset_inventory_db()
    _complete("ticket-a", "rfp-a")
    _complete("ticket-b", "rfp-b")
    assert record_arrival("ticket-a") is True
    assert record_arrival("ticket-b") is True
    rows = _rows()
    assert [row.payload["ticket_id"] for row in rows] == ["ticket-a", "ticket-b"]
    cursor = int(rows[-1].id)
    replay = rows_for_replay(cursor, overlap=32, limit=50)
    assert [row.payload["ticket_id"] for row in replay] == ["ticket-a", "ticket-b"]
    reset_engine()
    assert latest_cursor() == cursor


def test_concurrent_writers_do_not_duplicate() -> None:
    reset_inventory_db()
    _complete("ticket-race", "rfp-race")
    errors = []

    def once() -> None:
        try:
            record_arrival("ticket-race")
        except Exception as exc:  # pragma: no cover - asserted below
            errors.append(exc)

    threads = [Thread(target=once) for _ in range(2)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert len(_rows()) == 1


def test_missing_and_bad_tokens_send_no_event_bytes() -> None:
    reset_auth_db()
    reset_inventory_db()
    anonymous = client.get("/notifications/stream")
    assert anonymous.status_code == 401
    assert "event:" not in anonymous.text
    assert "text/event-stream" not in anonymous.headers.get("content-type", "")

    header = auth_header(email="sse-user@healthcore.example")
    malformed = client.get("/notifications/stream", headers={**header, "Last-Event-ID": "abc"})
    assert malformed.status_code == 422
    assert "event:" not in malformed.text

    ahead = client.get("/notifications/stream", headers={**header, "Last-Event-ID": "999999"})
    assert ahead.status_code == 409
    assert ahead.json()["recovery_code"] == "cursor_expired"

    reset_token = create_reset_token(user_id=1, jti="reset-jti")
    reset = client.get("/notifications/stream", headers={"Authorization": f"Bearer {reset_token}"})
    assert reset.status_code == 401
    assert "rfp_ticket_created" not in reset.text

    inactive = create_user(
        email="inactive-sse@healthcore.example",
        hashed_password=hash_password("secret123"),
        is_active=False,
    )
    token = create_access_token(user_id=int(inactive["id"]), expires_minutes=-1)
    expired = client.get("/notifications/stream", headers={"Authorization": f"Bearer {token}"})
    assert expired.status_code == 401
    assert "event:" not in expired.text


def test_authenticated_frames_flush_and_reach_two_viewers() -> None:
    reset_auth_db()
    reset_inventory_db()
    _complete("ticket-live", "rfp-live")
    record_arrival("ticket-live")
    header = auth_header(email="sse-live@healthcore.example")
    _stream_env("2")
    os.environ["REQUEST_TIMING"] = "1"
    try:
        first = client.get("/notifications/stream", headers={**header, "Last-Event-ID": "0"})
        second = client.get("/notifications/stream", headers={**header, "Last-Event-ID": "0"})
    finally:
        os.environ["REQUEST_TIMING"] = "0"
        os.environ["NOTIFICATION_MAX_LOOPS"] = "0"
    for response in (first, second):
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        assert response.headers["cache-control"] == "no-cache"
        assert response.headers["x-accel-buffering"] == "no"
        body = response.text
        assert ": connected\n\n" in body
        assert "event: stream_ready" in body
        assert "event: rfp_ticket_created" in body
        assert '"ticket_id":"ticket-live"' in body
        assert '"status":"analyzing"' in body
        assert "\n\n" in body
        assert ": keep-alive\n\n" in body


def test_stream_flushes_the_first_comment_before_the_poll_loop() -> None:
    reset_auth_db()
    reset_inventory_db()
    header = auth_header(email="sse-flush@healthcore.example")
    token = header["Authorization"].split(" ", 1)[1]
    os.environ["NOTIFICATION_POLL_SECONDS"] = "30"
    os.environ["NOTIFICATION_HEARTBEAT_SECONDS"] = "30"
    os.environ["NOTIFICATION_MAX_LOOPS"] = "0"
    os.environ["REQUEST_TIMING"] = "1"

    async def read_first() -> tuple[int, bytes]:
        messages: list[dict] = []
        started = asyncio.Event()

        async def receive():
            await asyncio.sleep(30)
            return {"type": "http.disconnect"}

        async def send(message: dict) -> None:
            messages.append(message)
            if message["type"] == "http.response.body" and message.get("body"):
                started.set()

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "GET",
            "scheme": "http",
            "path": "/notifications/stream",
            "raw_path": b"/notifications/stream",
            "query_string": b"",
            "headers": [
                (b"authorization", f"Bearer {token}".encode()),
                (b"host", b"test"),
            ],
            "client": ("127.0.0.1", 123),
            "server": ("test", 80),
        }
        task = asyncio.create_task(app(scope, receive, send))
        await asyncio.wait_for(started.wait(), timeout=2)
        status = next(item["status"] for item in messages if item["type"] == "http.response.start")
        body = b"".join(item.get("body", b"") for item in messages if item["type"] == "http.response.body")
        task.cancel()
        return status, body

    try:
        status_code, body = asyncio.run(read_first())
    finally:
        os.environ["REQUEST_TIMING"] = "0"
        os.environ["NOTIFICATION_POLL_SECONDS"] = "1"
        os.environ["NOTIFICATION_HEARTBEAT_SECONDS"] = "15"
    assert status_code == 200
    assert body.startswith(b": connected\n\n")
