"""Part 2 refuses a bad Part 1 handoff before any generator runs."""

import pytest

from pipelines.rfp_intake.handoff import InputRejected, validate_part1, validate_part3
from pipelines.rfp_intake.schemas import DEPARTMENTS


def _packet() -> dict:
    departments = []
    for department_id, info in DEPARTMENTS.items():
        departments.append(
            {
                "department_id": department_id,
                "owner": info["owner"],
                "key_aspects": ["known fact"],
                "open_questions": [],
            }
        )
    return {
        "contains_phi": False,
        "client_country": "US",
        "currency": "USD",
        "departments": departments,
    }


def test_phi_handoff_stops_before_a_generator() -> None:
    packet = _packet()
    packet["contains_phi"] = True
    calls = {"count": 0}

    def complete(_system: str, _user: str) -> dict:
        calls["count"] += 1
        return {}

    with pytest.raises(InputRejected):
        validate_part1(packet)
    assert calls["count"] == 0


def test_part3_handoff_requires_every_department() -> None:
    sections = []
    for department_id in ("revenue", "clinical", "compliance"):
        sections.append(
            {
                "department_id": department_id,
                "owner": DEPARTMENTS[department_id]["owner"],
                "draft_content": "A safe draft with no protected text.",
                "evaluation": {"overall_pass": True},
                "attempts_used": 1,
                "disposition": "passed",
                "contains_phi": False,
            }
        )
    payload = {"contains_phi": False, "sections": sections}
    assert validate_part3(payload, max_attempts=3)["sections"][0]["department_id"] == "revenue"
    payload["sections"] = sections[:2]
    with pytest.raises(InputRejected):
        validate_part3(payload, max_attempts=3)
