"""Approval branches interrupt independently."""

import json

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.checkpoint.sqlite import SqliteSaver

from pipelines.rfp_intake.approval_checkpoint import thread_id
from pipelines.rfp_intake.approval_graph import resume_branch, start_branches
from pipelines.rfp_intake.part3_handoff import prepare_handoff
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

from rfp_approval_fixtures import OWNERS, keep_text_reviser, ready_handoff


def _start(ticket_id: str = "ticket-a", saver=None, **overrides):
    store: dict = {}
    checkpointer = saver or InMemorySaver()
    prepared = prepare_handoff(ready_handoff(ticket_id, **overrides))
    views = start_branches(prepared, checkpointer, keep_text_reviser(store))
    return prepared, views, checkpointer, store


def test_each_branch_interrupts_on_its_own_thread() -> None:
    prepared, views, _saver, _store = _start()
    assert set(views) == {"revenue", "clinical", "compliance"}
    for department_id, view in views.items():
        assert view["interrupted"] is True
        assert view["thread_id"] == thread_id(prepared["ticket_id"], department_id)
        payload = view["interrupt"]
        assert payload["department_id"] == department_id
        assert "draft_content" not in payload
        assert PHI_PATIENT_MARKER not in json.dumps(payload)


def test_two_tickets_do_not_share_checkpoints() -> None:
    _first, left, saver, _store = _start("ticket-left")
    _second, right, _same, _store = _start("ticket-right", saver=saver)
    resume_branch(
        "ticket-left",
        "clinical",
        {
            "event_id": "left-clinical",
            "decision": "approve",
            "content_version": left["clinical"]["values"]["content_version"],
            "content_hash": left["clinical"]["values"]["content_hash"],
            "actor_id": OWNERS["clinical"][0],
            "checkpoint_id": left["clinical"]["checkpoint_id"],
            "approval_version": left["clinical"]["values"]["approval_version"],
        },
        saver,
        keep_text_reviser({}),
    )
    again = start_branches(prepare_handoff(ready_handoff("ticket-right")), saver, keep_text_reviser({}))
    assert again["revenue"]["interrupted"] is True
    assert again["revenue"]["values"]["content_hash"] == right["revenue"]["values"]["content_hash"]
    assert again["revenue"]["values"]["status"] != "approved"


def test_restart_resumes_the_same_sqlite_thread(tmp_path) -> None:
    path = tmp_path / "rfp-approval.sqlite"
    prepared = prepare_handoff(ready_handoff("ticket-disk"))
    with SqliteSaver.from_conn_string(str(path)) as saver:
        views = start_branches(prepared, saver, keep_text_reviser({}))
        assert views["clinical"]["interrupted"] is True
    with SqliteSaver.from_conn_string(str(path)) as saver:
        resumed = resume_branch(
            "ticket-disk",
            "clinical",
            {
                "event_id": "disk-1",
                "decision": "approve",
                "content_version": views["clinical"]["values"]["content_version"],
                "content_hash": views["clinical"]["values"]["content_hash"],
                "actor_id": OWNERS["clinical"][0],
                "checkpoint_id": views["clinical"]["checkpoint_id"],
                "approval_version": views["clinical"]["values"]["approval_version"],
            },
            saver,
            keep_text_reviser({}),
        )
    assert resumed["values"]["status"] == "approved"
    assert resumed["values"]["decision_actor_id"] == OWNERS["clinical"][0]
    assert resumed["interrupted"] is False
