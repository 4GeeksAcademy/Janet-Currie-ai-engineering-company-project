"""Deterministic HealthCore conflict rules. No model chooses the arbiter."""

from __future__ import annotations

from pipelines.rfp_intake.approval_contract import (
    RESOLUTION_ACTIONS,
    has_baa,
    has_dpa,
    has_uk_gdpr,
)
from pipelines.rfp_intake.privacy import PHI_DIAGNOSIS_MARKER, PHI_PATIENT_MARKER, inspect_text
from pipelines.rfp_intake.schemas import DEPARTMENTS

TRIGGER_PHI = "phi-detected"
TRIGGER_BAA = "baa-dpa-mismatch"
TRIGGER_CAPACITY = "capacity-vs-population"


def _case(trigger_id: str, arbiter: str, affected: list[str], actions: list[str]) -> dict:
    return {
        "trigger_id": trigger_id,
        "arbiter_department_id": arbiter,
        "arbiter_name": DEPARTMENTS[arbiter]["owner"],
        "affected_departments": affected,
        "resolution_actions": actions,
    }


def detect_conflicts(
    sections: list[dict],
    *,
    country: str | None,
    covered_population: int | None = None,
    clinical_capacity: int | None = None,
    proposed_population: int | None = None,
) -> list[dict]:
    """Return safe trigger records. Matched text is not included."""

    drafts = {item.get("department_id"): item.get("draft_content") or "" for item in sections}
    phi_departments = []
    for department_id, draft in drafts.items():
        flagged = bool(next((item.get("contains_phi") for item in sections if item.get("department_id") == department_id), False))
        if flagged or inspect_text(draft).contains_phi:
            phi_departments.append(department_id)
        elif PHI_PATIENT_MARKER in draft or PHI_DIAGNOSIS_MARKER in draft:
            phi_departments.append(department_id)
    if phi_departments:
        return [_case(TRIGGER_PHI, "compliance", phi_departments, ["request_changes"])]

    affected: list[str] = []
    compliance = drafts.get("compliance") or ""
    if country == "US":
        if not has_baa(compliance):
            affected.append("compliance")
        for department_id, draft in drafts.items():
            if has_dpa(draft) or has_uk_gdpr(draft):
                if department_id not in affected:
                    affected.append(department_id)
    elif country == "UK":
        if not has_dpa(compliance) or not has_uk_gdpr(compliance):
            affected.append("compliance")
        for department_id, draft in drafts.items():
            if has_baa(draft) and not (has_dpa(draft) and has_uk_gdpr(draft)):
                if department_id not in affected:
                    affected.append(department_id)
    cases = []
    if affected:
        cases.append(_case(TRIGGER_BAA, "compliance", affected, ["request_changes"]))

    population = proposed_population if isinstance(proposed_population, int) else covered_population
    if isinstance(clinical_capacity, int) and isinstance(population, int) and clinical_capacity < population:
        cases.append(
            _case(
                TRIGGER_CAPACITY,
                "revenue",
                ["revenue", "clinical"],
                sorted(RESOLUTION_ACTIONS),
            )
        )
    return cases


def triggers_for(department_id: str, cases: list[dict]) -> list[str]:
    return [
        item["trigger_id"]
        for item in cases
        if department_id in item.get("affected_departments") or []
    ]
