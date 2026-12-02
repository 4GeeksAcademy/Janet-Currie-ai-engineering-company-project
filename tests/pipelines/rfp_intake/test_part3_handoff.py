"""Part 3 rejects a handoff that Parts 1 and 2 would not release."""

import pytest

from pipelines.rfp_intake.approval_contract import Part3Rejected
from pipelines.rfp_intake.part3_handoff import prepare_handoff
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

from rfp_approval_fixtures import PHI, ready_handoff, section


def test_ready_handoff_versions_the_stored_draft() -> None:
    prepared = prepare_handoff(ready_handoff())
    assert [item["department_id"] for item in prepared["sections"]] == ["revenue", "clinical", "compliance"]
    assert prepared["sections"][0]["content_version"] == 1
    assert prepared["sections"][0]["content_hash"]
    assert "draft_content" not in prepared["conflicts"][0] if prepared["conflicts"] else True


def test_discarded_and_phi_tickets_do_not_start() -> None:
    with pytest.raises(Part3Rejected) as discarded:
        prepare_handoff(ready_handoff(status="discarded"))
    assert discarded.value.reason_code == "not_ready"
    with pytest.raises(Part3Rejected) as phi:
        prepare_handoff(ready_handoff(contains_phi=True))
    assert phi.value.reason_code == "phi"


def test_phi_draft_stops_before_a_branch_is_created() -> None:
    payload = ready_handoff()
    payload["sections"][1] = section("clinical", f"Scope includes {PHI_PATIENT_MARKER}.")
    with pytest.raises(Part3Rejected) as exc:
        prepare_handoff(payload)
    assert exc.value.reason_code == "draft"
    assert PHI not in exc.value.reason_code


def test_missing_mapping_and_duplicate_user_fail_closed() -> None:
    payload = ready_handoff()
    del payload["approvers"]["clinical"]
    with pytest.raises(Part3Rejected) as missing:
        prepare_handoff(payload)
    assert missing.value.reason_code == "approver_mapping"
    payload = ready_handoff()
    payload["approvers"]["clinical"]["user_id"] = payload["approvers"]["revenue"]["user_id"]
    with pytest.raises(Part3Rejected):
        prepare_handoff(payload)


def test_final_document_blocks_a_second_start() -> None:
    with pytest.raises(Part3Rejected) as exc:
        prepare_handoff(ready_handoff(final_document_exists=True))
    assert exc.value.reason_code == "final_document"
