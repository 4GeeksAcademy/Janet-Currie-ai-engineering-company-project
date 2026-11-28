"""Validate the Part 1 input and the Part 3 handoff. Neither step calls a model."""

from __future__ import annotations

from pipelines.rfp_intake.guidelines import WITHHELD_DRAFT
from pipelines.rfp_intake.privacy import PHI_DIAGNOSIS_MARKER, PHI_PATIENT_MARKER
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER, DEPARTMENTS


class InputRejected(ValueError):
    def __init__(self, reason_code: str) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code


def validate_part1(packet: dict) -> None:
    if packet.get("contains_phi"):
        raise InputRejected("phi")
    country = packet.get("client_country")
    currency = packet.get("currency")
    if country not in {"US", "UK"}:
        raise InputRejected("country")
    expected = "USD" if country == "US" else "GBP"
    if currency != expected:
        raise InputRejected("currency")
    departments = list(packet.get("departments") or [])
    ids = [item.get("department_id") for item in departments]
    if len(ids) != len(set(ids)) or set(ids) != set(DEPARTMENT_ORDER):
        raise InputRejected("departments")
    if "compliance" not in ids:
        raise InputRejected("compliance")
    for item in departments:
        department_id = item["department_id"]
        if item.get("owner") != DEPARTMENTS[department_id]["owner"]:
            raise InputRejected("owner")
        if not item.get("key_aspects") and not item.get("open_questions"):
            raise InputRejected("empty_section")


def validate_part3(payload: dict, *, max_attempts: int) -> dict:
    if payload.get("contains_phi"):
        raise InputRejected("phi")
    sections = list(payload.get("sections") or [])
    ids = [item.get("department_id") for item in sections]
    if ids != list(DEPARTMENT_ORDER):
        raise InputRejected("departments")
    for item in sections:
        department_id = item["department_id"]
        if item.get("owner") != DEPARTMENTS[department_id]["owner"]:
            raise InputRejected("owner")
        draft = item.get("draft_content") or ""
        if not draft or PHI_PATIENT_MARKER in draft or PHI_DIAGNOSIS_MARKER in draft:
            raise InputRejected("draft")
        if item.get("contains_phi") and draft != WITHHELD_DRAFT:
            raise InputRejected("draft")
        evaluation = item.get("evaluation") or {}
        if "overall_pass" not in evaluation:
            raise InputRejected("evaluation")
        attempts = int(item.get("attempts_used") or 0)
        if attempts < 1 or attempts > max_attempts:
            raise InputRejected("attempts")
        if item.get("approval_status") or item.get("approver"):
            raise InputRejected("approval")
    if not any(item["department_id"] == "compliance" for item in sections):
        raise InputRejected("compliance")
    return payload
