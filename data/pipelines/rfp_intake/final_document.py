"""Deterministic final proposal. Approved section text is copied, not rewritten."""

from __future__ import annotations

from pipelines.rfp_intake.approval_contract import Part3Rejected, content_hash, has_baa, has_dpa, has_uk_gdpr
from pipelines.rfp_intake.privacy import inspect_text
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER, DEPARTMENTS

_TITLES = {
    "revenue": "1. Commercial Terms",
    "clinical": "2. Clinical Delivery and Feasibility",
    "compliance": "3. Compliance and Data Governance",
}


def assemble_final_document(
    *,
    client_name: str | None,
    program_type: str | None,
    country: str | None,
    currency: str | None,
    sections: list[dict],
    generated_at: str,
) -> dict:
    expected_currency = "USD" if country == "US" else "GBP" if country == "UK" else ""
    if currency != expected_currency:
        raise Part3Rejected("currency")
    by_id = {item.get("department_id"): item for item in sections}
    if list(by_id) != list(DEPARTMENT_ORDER) and set(by_id) != set(DEPARTMENT_ORDER):
        raise Part3Rejected("departments")
    if "compliance" not in by_id:
        raise Part3Rejected("compliance")
    blocks = []
    refs = []
    for department_id in DEPARTMENT_ORDER:
        item = by_id.get(department_id)
        if item is None:
            raise Part3Rejected("departments")
        if item.get("status") != "approved":
            raise Part3Rejected("approval")
        draft = item.get("draft_content") or ""
        digest = item.get("content_hash")
        if not draft or content_hash(draft) != digest:
            raise Part3Rejected("hash")
        if item.get("contains_phi") or inspect_text(draft).contains_phi:
            raise Part3Rejected("phi")
        blocks.append(f"{_TITLES[department_id]}\n{draft}")
        refs.append(
            {
                "department_id": department_id,
                "content_version": item.get("content_version"),
                "content_hash": digest,
            }
        )
    compliance = by_id["compliance"]["draft_content"]
    if country == "US" and not has_baa(compliance):
        raise Part3Rejected("agreement")
    if country == "UK" and not (has_dpa(compliance) and has_uk_gdpr(compliance)):
        raise Part3Rejected("agreement")
    body = "\n\n".join(
        [
            "HealthCore Digital Proposal",
            f"Client: {client_name or 'Not stated'}",
            f"Program: {program_type or 'Not stated'}",
            f"Currency: {currency}",
            f"Generated: {generated_at}",
            *blocks,
        ]
    )
    if inspect_text(body).contains_phi:
        raise Part3Rejected("phi")
    return {
        "currency": currency,
        "rendered_markdown": body,
        "content_hash": content_hash(body),
        "sections": refs,
        "created_by": "rfp_approval_workflow",
        "owners": [DEPARTMENTS[department_id]["owner"] for department_id in DEPARTMENT_ORDER],
    }
