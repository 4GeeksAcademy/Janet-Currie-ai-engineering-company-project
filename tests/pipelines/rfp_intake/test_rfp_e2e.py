"""Simulated owners carry one ticket from a Part 2 handoff to a final document."""

import json

from langgraph.checkpoint.memory import InMemorySaver

from pipelines.rfp_intake.approval_graph import resume_branch, start_branches
from pipelines.rfp_intake.final_document import assemble_final_document
from pipelines.rfp_intake.part3_handoff import prepare_handoff
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

from rfp_approval_fixtures import OWNERS, decision_for, keep_text_reviser, ready_handoff, section


def _approve_all(prepared, saver, reviser):
    views = start_branches(prepared, saver, reviser)
    assert views["revenue"]["interrupted"] is True
    clinical = resume_branch(
        prepared["ticket_id"],
        "clinical",
        decision_for(views["clinical"], OWNERS["clinical"][0]),
        saver,
        reviser,
    )
    still = start_branches(prepared, saver, reviser)
    assert clinical["values"]["status"] == "approved"
    assert still["revenue"]["interrupted"] is True
    compliance = resume_branch(
        prepared["ticket_id"],
        "compliance",
        decision_for(still["compliance"], OWNERS["compliance"][0]),
        saver,
        reviser,
    )
    waiting = start_branches(prepared, saver, reviser)
    assert compliance["values"]["status"] == "approved"
    assert waiting["revenue"]["interrupted"] is True
    revenue = resume_branch(
        prepared["ticket_id"],
        "revenue",
        decision_for(waiting["revenue"], OWNERS["revenue"][0]),
        saver,
        reviser,
    )
    return revenue, waiting


def test_meridian_approvals_converge_on_one_document() -> None:
    saver = InMemorySaver()
    prepared = prepare_handoff(ready_handoff("meridian"))
    calls = {"model": 0}

    def reviser(state, decision):
        calls["model"] += 1
        return keep_text_reviser({})(state, decision)

    revenue, _waiting = _approve_all(prepared, saver, reviser)
    assert revenue["values"]["status"] == "approved"
    assert calls["model"] == 0
    sections = []
    for item in prepared["sections"]:
        sections.append(
            {
                "department_id": item["department_id"],
                "draft_content": item["draft_content"],
                "content_hash": item["content_hash"],
                "content_version": 1,
                "status": "approved",
                "contains_phi": False,
            }
        )
    document = assemble_final_document(
        client_name=prepared["client_name"],
        program_type=prepared["program_type"],
        country="US",
        currency="USD",
        sections=sections,
        generated_at="2026-11-30T18:00:00+00:00",
    )
    assert "Currency: USD" in document["rendered_markdown"]
    assert PHI_PATIENT_MARKER not in json.dumps(document)
    nodes = [event["node_name"] for event in revenue["values"]["trace"]]
    assert "guard" in nodes and "approve" in nodes
    assert all("draft_content" not in event for event in revenue["values"]["trace"])


def test_thames_document_uses_gbp() -> None:
    payload = ready_handoff(
        "thames",
        client_name="Thames Valley University",
        client_country="UK",
        currency="GBP",
        program_type="referral_network",
        sections=[
            section("revenue", "Commercial terms use GBP. No budget figure is stated."),
            section("clinical", "Satellite clinics and the referral network remain assumptions."),
            section("compliance", "A Data Processing Agreement (DPA) applies under UK GDPR."),
        ],
    )
    prepared = prepare_handoff(payload)
    saver = InMemorySaver()
    _approve_all(prepared, saver, keep_text_reviser({}))
    document = assemble_final_document(
        client_name="Thames Valley University",
        program_type="referral_network",
        country="UK",
        currency="GBP",
        sections=[
            {
                "department_id": item["department_id"],
                "draft_content": item["draft_content"],
                "content_hash": item["content_hash"],
                "content_version": item["content_version"],
                "status": "approved",
                "contains_phi": False,
            }
            for item in prepared["sections"]
        ],
        generated_at="2026-11-30T18:00:00+00:00",
    )
    assert "Currency: GBP" in document["rendered_markdown"]
    assert "UK GDPR" in document["rendered_markdown"]
