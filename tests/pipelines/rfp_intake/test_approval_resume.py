"""Human decisions bind the exact draft version."""

import json

import pytest
from langgraph.checkpoint.memory import InMemorySaver

from pipelines.rfp_intake.approval_contract import ApprovalError
from pipelines.rfp_intake.approval_graph import resume_branch, start_branches
from pipelines.rfp_intake.part3_handoff import prepare_handoff
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

from rfp_approval_fixtures import OWNERS, decision_for, keep_text_reviser, ready_handoff


def _open(ticket_id: str = "ticket-decide"):
    saver = InMemorySaver()
    store: dict = {}
    prepared = prepare_handoff(ready_handoff(ticket_id))
    views = start_branches(prepared, saver, keep_text_reviser(store))
    return saver, store, views


def test_approve_binds_user_version_and_time() -> None:
    saver, _store, views = _open()
    view = resume_branch("ticket-decide", "clinical", decision_for(views["clinical"], OWNERS["clinical"][0]), saver, keep_text_reviser({}))
    assert view["values"]["status"] == "approved"
    assert view["values"]["decision_actor_id"] == "2"
    assert view["values"]["content_version"] == 1
    assert view["values"]["decided_at"]
    current = start_branches(prepare_handoff(ready_handoff("ticket-decide")), saver, keep_text_reviser({}))
    assert current["revenue"]["interrupted"] is True
    assert current["revenue"]["values"]["status"] != "approved"


def test_wrong_owner_and_display_name_do_not_approve() -> None:
    saver, _store, views = _open()
    with pytest.raises(ApprovalError) as exc:
        resume_branch(
            "ticket-decide",
            "revenue",
            decision_for(views["revenue"], "999", actor_name="Tom Callahan"),
            saver,
            keep_text_reviser({}),
        )
    assert exc.value.reason_code == "owner"
    fresh = start_branches(prepare_handoff(ready_handoff("ticket-decide")), saver, keep_text_reviser({}))
    assert fresh["revenue"]["interrupted"] is True
    assert fresh["revenue"]["values"]["status"] != "approved"


def test_stale_version_is_rejected_and_duplicate_approve_is_idempotent() -> None:
    saver, _store, views = _open()
    stale = decision_for(views["clinical"], OWNERS["clinical"][0])
    stale["content_version"] = 9
    with pytest.raises(ApprovalError) as exc:
        resume_branch("ticket-decide", "clinical", stale, saver, keep_text_reviser({}))
    assert exc.value.reason_code == "stale_version"
    choice = decision_for(views["clinical"], OWNERS["clinical"][0], event_id="same-event")
    first = resume_branch("ticket-decide", "clinical", choice, saver, keep_text_reviser({}))
    second = resume_branch("ticket-decide", "clinical", choice, saver, keep_text_reviser({}))
    assert first["values"]["status"] == "approved"
    assert second["values"]["content_hash"] == first["values"]["content_hash"]
    conflict = decision_for(views["clinical"], OWNERS["clinical"][0], kind="reject", reason_code="reject_current_version", comment="Stop this version.")
    with pytest.raises(ApprovalError) as rejected:
        resume_branch("ticket-decide", "clinical", conflict, saver, keep_text_reviser({}))
    assert rejected.value.reason_code == "conflict"


def test_request_changes_revises_only_that_section() -> None:
    saver, store, views = _open()
    choice = decision_for(
        views["clinical"],
        OWNERS["clinical"][0],
        kind="request_changes",
        reason_code="clinical_scope",
        comment="Clarify which sites cover the stated population.",
    )
    updated = resume_branch("ticket-decide", "clinical", choice, saver, keep_text_reviser(store))
    assert updated["interrupted"] is True
    assert updated["values"]["content_version"] == 2
    assert updated["values"]["revision_round"] == 1
    revenue = start_branches(prepare_handoff(ready_handoff("ticket-decide")), saver, keep_text_reviser(store))
    assert revenue["revenue"]["values"]["content_version"] == 1
    assert PHI_PATIENT_MARKER not in json.dumps(updated["values"])


def test_third_human_round_is_blocked() -> None:
    saver, store, views = _open()
    current = views["revenue"]
    for _round in range(2):
        current = resume_branch(
            "ticket-decide",
            "revenue",
            decision_for(
                current,
                OWNERS["revenue"][0],
                kind="request_changes",
                reason_code="commercial_terms",
                comment="Keep the currency as USD.",
            ),
            saver,
            keep_text_reviser(store),
        )
    assert current["values"]["revision_round"] == 2
    blocked = resume_branch(
        "ticket-decide",
        "revenue",
        decision_for(
            current,
            OWNERS["revenue"][0],
            kind="request_changes",
            reason_code="commercial_terms",
            comment="One more pass.",
        ),
        saver,
        keep_text_reviser(store),
    )
    assert blocked["values"]["status"] == "blocked"
    assert blocked["values"]["block_reason"] == "revision_limit_reached"
    assert blocked["interrupted"] is False


def test_reject_blocks_completion_until_the_owner_requests_changes() -> None:
    saver, store, views = _open()
    rejected = resume_branch(
        "ticket-decide",
        "revenue",
        decision_for(
            views["revenue"],
            OWNERS["revenue"][0],
            kind="reject",
            reason_code="reject_current_version",
            comment="The commercial terms are not acceptable.",
        ),
        saver,
        keep_text_reviser(store),
    )
    assert rejected["values"]["status"] == "rejected"
    assert rejected["interrupted"] is True
    reopened = resume_branch(
        "ticket-decide",
        "revenue",
        decision_for(
            rejected,
            OWNERS["revenue"][0],
            kind="request_changes",
            reason_code="commercial_terms",
            comment="Revise the payment structure.",
        ),
        saver,
        keep_text_reviser(store),
    )
    assert reopened["values"]["content_version"] == 2
    assert reopened["interrupted"] is True


def test_phi_comment_never_reaches_the_checkpoint() -> None:
    saver, _store, views = _open()
    with pytest.raises(ApprovalError) as exc:
        resume_branch(
            "ticket-decide",
            "compliance",
            decision_for(
                views["compliance"],
                OWNERS["compliance"][0],
                kind="reject",
                reason_code="privacy_or_agreement",
                comment=f"See {PHI_PATIENT_MARKER}",
            ),
            saver,
            keep_text_reviser({}),
        )
    assert exc.value.reason_code == "phi"
    fresh = start_branches(prepare_handoff(ready_handoff("ticket-decide")), saver, keep_text_reviser({}))
    assert PHI_PATIENT_MARKER not in json.dumps(fresh["compliance"]["values"])
