"""Shared Part 3 fixtures for pipeline tests."""

from __future__ import annotations

from uuid import uuid4

from pipelines.rfp_intake.approval_contract import content_hash, evaluation_summary
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

PASSED = {
    "overall_pass": True,
    "readability": {"pass": True, "score": 50, "metric": "flesch_reading_ease", "details": []},
    "relevance": {"pass": True, "missing_aspects": [], "unsupported_claims": []},
    "compliance": {"pass": True, "violations": [], "contains_phi": False},
}

OWNERS = {
    "revenue": ("1", "Tom Callahan"),
    "clinical": ("2", "Dr. Marcus Reid"),
    "compliance": ("3", "Claire Whitfield"),
}


def section(department_id: str, text: str, evaluation: dict | None = None, *, disposition: str = "passed") -> dict:
    return {
        "department_id": department_id,
        "owner": OWNERS[department_id][1],
        "draft_content": text,
        "evaluation": evaluation or PASSED,
        "attempts_used": 1,
        "disposition": disposition,
        "contains_phi": False,
    }


def ready_handoff(ticket_id: str = "ticket-a", **overrides) -> dict:
    payload = {
        "ticket_id": ticket_id,
        "rfp_id": "rfp-a",
        "status": "under_evaluation",
        "processing_state": "succeeded",
        "client_name": "Meridian Manufacturing, Inc.",
        "client_country": "US",
        "currency": "USD",
        "program_type": "occupational_health",
        "covered_population": 800,
        "contains_phi": False,
        "approvers": {
            department_id: {"user_id": user_id, "display_name": name, "active": True}
            for department_id, (user_id, name) in OWNERS.items()
        },
        "sections": [
            section("revenue", "Commercial terms use USD for the stated workforce of 800."),
            section("clinical", "On-site services for the stated workforce of 800. Capacity remains an open question."),
            section("compliance", "A Business Associate Agreement (BAA) is required under HIPAA."),
        ],
    }
    payload.update(overrides)
    return payload


def keep_text_reviser(store: dict):
    def reviser(state: dict, _decision: dict) -> dict:
        version = int(state["content_version"]) + 1
        text = f"Revised {state['department_id']} version {version}. USD only."
        store[(state["department_id"], version)] = text
        summary = evaluation_summary(PASSED)
        return {
            "content_version": version,
            "content_hash": content_hash(text),
            "evaluation_summary": summary,
            "conflict_triggers": [],
            "privacy_blocked": False,
            "hard_blocked": False,
        }

    return reviser


def decision_for(view: dict, actor_id: str, kind: str = "approve", **extra) -> dict:
    values = view["values"]
    body = {
        "event_id": extra.pop("event_id", uuid4().hex),
        "decision": kind,
        "content_version": values["content_version"],
        "content_hash": values["content_hash"],
        "actor_id": actor_id,
        "checkpoint_id": view["checkpoint_id"],
        "approval_version": values.get("approval_version"),
        "comment": extra.pop("comment", None),
        "reason_code": extra.pop("reason_code", None),
    }
    body.update(extra)
    return body


PHI = PHI_PATIENT_MARKER
