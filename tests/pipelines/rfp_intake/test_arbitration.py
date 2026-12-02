"""Fixed arbiters. Application code selects the route."""

import json

from pipelines.rfp_intake.arbitration import TRIGGER_BAA, TRIGGER_CAPACITY, TRIGGER_PHI, detect_conflicts
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

from rfp_approval_fixtures import section


def _sections(compliance: str, clinical: str = "On-site services for the stated workforce of 800.") -> list[dict]:
    return [
        section("revenue", "Commercial terms use USD for the stated workforce of 800."),
        section("clinical", clinical),
        section("compliance", compliance),
    ]


def test_phi_routes_to_claire_and_hides_the_marker() -> None:
    cases = detect_conflicts(
        _sections(f"Compliance note {PHI_PATIENT_MARKER}"),
        country="US",
        covered_population=800,
        clinical_capacity=100,
    )
    assert [item["trigger_id"] for item in cases] == [TRIGGER_PHI]
    assert cases[0]["arbiter_name"] == "Claire Whitfield"
    assert cases[0]["arbiter_department_id"] == "compliance"
    assert PHI_PATIENT_MARKER not in json.dumps(cases)


def test_baa_mismatch_covers_us_and_uk() -> None:
    us = detect_conflicts(_sections("A DPA covers this work."), country="US")
    assert us[0]["trigger_id"] == TRIGGER_BAA
    assert us[0]["arbiter_department_id"] == "compliance"
    uk = detect_conflicts(
        [
            section("revenue", "Commercial terms use GBP for the stated student body."),
            section("clinical", "Satellite clinics stay an assumption."),
            section("compliance", "A Business Associate Agreement (BAA) is named here."),
        ],
        country="UK",
    )
    assert uk[0]["trigger_id"] == TRIGGER_BAA
    assert uk[0]["arbiter_name"] == "Claire Whitfield"


def test_capacity_routes_to_tom_only_after_phi_is_clear() -> None:
    clear = detect_conflicts(
        _sections("A Business Associate Agreement (BAA) is required under HIPAA."),
        country="US",
        covered_population=800,
        clinical_capacity=700,
    )
    assert clear[-1]["trigger_id"] == TRIGGER_CAPACITY
    assert clear[-1]["arbiter_department_id"] == "revenue"
    assert clear[-1]["arbiter_name"] == "Tom Callahan"
    assert "reduce_proposed_population" in clear[-1]["resolution_actions"]
    hidden = detect_conflicts(
        _sections(f"Note {PHI_PATIENT_MARKER}"),
        country="US",
        covered_population=800,
        clinical_capacity=700,
    )
    assert [item["trigger_id"] for item in hidden] == [TRIGGER_PHI]
