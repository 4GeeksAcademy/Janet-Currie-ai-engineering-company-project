"""The final document copies approved text in a fixed order."""

import pytest

from pipelines.rfp_intake.approval_contract import Part3Rejected, content_hash
from pipelines.rfp_intake.final_document import assemble_final_document
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

from rfp_approval_fixtures import ready_handoff


def _approved(prepared: dict) -> list[dict]:
    rows = []
    for section in prepared["sections"]:
        rows.append(
            {
                "department_id": section["department_id"],
                "draft_content": section["draft_content"],
                "content_hash": section["content_hash"],
                "content_version": section["content_version"],
                "status": "approved",
                "contains_phi": False,
            }
        )
    return rows


def test_assembly_keeps_exact_text_and_currency() -> None:
    from pipelines.rfp_intake.part3_handoff import prepare_handoff

    prepared = prepare_handoff(ready_handoff())
    document = assemble_final_document(
        client_name=prepared["client_name"],
        program_type=prepared["program_type"],
        country="US",
        currency="USD",
        sections=_approved(prepared),
        generated_at="2026-11-30T18:00:00+00:00",
    )
    body = document["rendered_markdown"]
    revenue = prepared["sections"][0]["draft_content"]
    clinical = prepared["sections"][1]["draft_content"]
    compliance = prepared["sections"][2]["draft_content"]
    assert body.index("1. Commercial Terms") < body.index("2. Clinical Delivery and Feasibility")
    assert body.index(revenue) < body.index(clinical) < body.index(compliance)
    assert "Currency: USD" in body
    assert document["content_hash"] == content_hash(body)
    again = assemble_final_document(
        client_name=prepared["client_name"],
        program_type=prepared["program_type"],
        country="US",
        currency="USD",
        sections=_approved(prepared),
        generated_at="2026-11-30T18:00:00+00:00",
    )
    assert again["content_hash"] == document["content_hash"]


def test_finalizer_refuses_incomplete_or_unsafe_input() -> None:
    from pipelines.rfp_intake.part3_handoff import prepare_handoff

    prepared = prepare_handoff(ready_handoff())
    sections = _approved(prepared)
    sections[0]["status"] = "pending"
    with pytest.raises(Part3Rejected) as pending:
        assemble_final_document(
            client_name="Meridian",
            program_type="occupational_health",
            country="US",
            currency="USD",
            sections=sections,
            generated_at="2026-11-30T18:00:00+00:00",
        )
    assert pending.value.reason_code == "approval"
    sections = _approved(prepared)
    sections[1]["content_hash"] = "0" * 64
    with pytest.raises(Part3Rejected) as stale:
        assemble_final_document(
            client_name="Meridian",
            program_type="occupational_health",
            country="US",
            currency="USD",
            sections=sections,
            generated_at="2026-11-30T18:00:00+00:00",
        )
    assert stale.value.reason_code == "hash"
    with pytest.raises(Part3Rejected) as currency:
        assemble_final_document(
            client_name="Thames",
            program_type="referral_network",
            country="UK",
            currency="USD",
            sections=_approved(prepared),
            generated_at="2026-11-30T18:00:00+00:00",
        )
    assert currency.value.reason_code == "currency"
    sections = _approved(prepared)
    sections[2]["draft_content"] = f"BAA {PHI_PATIENT_MARKER}"
    sections[2]["content_hash"] = content_hash(sections[2]["draft_content"])
    with pytest.raises(Part3Rejected) as phi:
        assemble_final_document(
            client_name="Meridian",
            program_type="occupational_health",
            country="US",
            currency="USD",
            sections=sections,
            generated_at="2026-11-30T18:00:00+00:00",
        )
    assert phi.value.reason_code == "phi"
