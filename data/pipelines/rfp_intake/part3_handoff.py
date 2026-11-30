"""Validate a reconstructed Part 2 handoff. This does not call a model."""

from __future__ import annotations

from pipelines.rfp_intake.approval_contract import (
    ENTRY_STATUSES,
    Part3Rejected,
    content_hash,
    evaluation_summary,
    expected_owner,
    require_owner_map,
)
from pipelines.rfp_intake.arbitration import detect_conflicts, triggers_for
from pipelines.rfp_intake.privacy import inspect_text
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER


def prepare_handoff(raw: dict) -> dict:
    if raw.get("contains_phi"):
        raise Part3Rejected("phi")
    if raw.get("final_document_exists"):
        raise Part3Rejected("final_document")
    if raw.get("processing_state") != "succeeded" or raw.get("status") not in ENTRY_STATUSES:
        raise Part3Rejected("not_ready")
    country = raw.get("client_country")
    currency = raw.get("currency")
    expected_currency = "USD" if country == "US" else "GBP" if country == "UK" else ""
    if currency != expected_currency:
        raise Part3Rejected("currency")
    mappings = require_owner_map(raw.get("approvers") or {})
    sections = list(raw.get("sections") or [])
    ids = [item.get("department_id") for item in sections]
    if ids != list(DEPARTMENT_ORDER):
        raise Part3Rejected("departments")
    prepared = []
    for item in sections:
        department_id = item["department_id"]
        if item.get("owner") != expected_owner(department_id):
            raise Part3Rejected("owner")
        draft = item.get("draft_content") or ""
        if not draft or item.get("contains_phi") or inspect_text(draft).contains_phi:
            raise Part3Rejected("draft")
        evaluation = item.get("evaluation") or {}
        if "overall_pass" not in evaluation:
            raise Part3Rejected("evaluation")
        digest = content_hash(draft)
        if item.get("content_hash") not in (None, digest):
            raise Part3Rejected("hash")
        prepared.append(
            {
                "department_id": department_id,
                "owner": item["owner"],
                "owner_user_id": mappings[department_id]["user_id"],
                "draft_content": draft,
                "content_version": int(item.get("content_version") or 1),
                "content_hash": digest,
                "evaluation_summary": evaluation_summary(evaluation, disposition=item.get("disposition")),
                "contains_phi": False,
                "attempts_used": int(item.get("attempts_used") or 1),
            }
        )
    cases = detect_conflicts(
        prepared,
        country=country,
        covered_population=raw.get("covered_population"),
        clinical_capacity=raw.get("clinical_capacity"),
        proposed_population=raw.get("proposed_population"),
    )
    for section in prepared:
        section["conflict_triggers"] = triggers_for(section["department_id"], cases)
        section["privacy_blocked"] = "phi-detected" in section["conflict_triggers"]
    return {
        "ticket_id": raw.get("ticket_id"),
        "rfp_id": raw.get("rfp_id"),
        "status": raw.get("status"),
        "client_name": raw.get("client_name"),
        "client_country": country,
        "currency": currency,
        "program_type": raw.get("program_type"),
        "covered_population": raw.get("covered_population"),
        "clinical_capacity": raw.get("clinical_capacity"),
        "proposed_population": raw.get("proposed_population"),
        "sections": prepared,
        "conflicts": cases,
        "approvers": mappings,
    }
