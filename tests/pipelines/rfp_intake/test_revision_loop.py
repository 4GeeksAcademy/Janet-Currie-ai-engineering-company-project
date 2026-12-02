"""Revision stays on the failed section and stops at the attempt limit."""

from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER
from pipelines.rfp_intake.response_graph import run_response

EASY = (
    "The client wants a clear health service for staff at the work site. "
    "The team will state known facts and leave the unknown price open. "
    "This note uses short words so a business reader can follow it with ease. "
)


def _packet() -> dict:
    def section(department_id: str, owner: str, aspect: str) -> dict:
        return {
            "department_id": department_id,
            "owner": owner,
            "key_aspects": [aspect],
            "open_questions": ["What is the budget?"],
            "aspects": [{"id": f"{department_id}-1", "text": aspect}],
        }

    return {
        "ticket_id": "ticket-1",
        "rfp_id": "rfp-1",
        "client_name": "Meridian",
        "client_country": "US",
        "currency": "USD",
        "program_type": "occupational_health",
        "covered_population": 800,
        "deadline": "2026-08-23",
        "budget_range": None,
        "contains_phi": False,
        "departments": [
            section("revenue", "Tom Callahan", "twelve month renewal option"),
            section("clinical", "Dr. Marcus Reid", "clinic three days a week"),
            section("compliance", "Claire Whitfield", "BAA and HIPAA apply"),
        ],
    }


def _draft(department_id: str, aspect: str) -> str:
    extra = "BAA and HIPAA apply." if department_id == "compliance" else ""
    return f"{EASY}{aspect}. {extra}"


def test_revision_passes_on_the_next_attempt_and_stops() -> None:
    calls = {"revenue": 0}

    def complete(_system: str, user: str) -> dict:
        department_id = next(item for item in ("revenue", "clinical", "compliance") if f"department_id: {item}" in user)
        aspect = next(
            section["key_aspects"][0]
            for section in _packet()["departments"]
            if section["department_id"] == department_id
        )
        if department_id == "revenue":
            calls["revenue"] += 1
            text = _draft(department_id, aspect if "revenue-1" in user and "previous_feedback:\nAdd" in user else "")
        else:
            text = _draft(department_id, aspect)
        return {
            "department_id": department_id,
            "section_title": department_id,
            "draft_content": text,
            "assumptions": [],
            "open_questions": ["What is the budget?"],
            "source_aspect_ids": [f"{department_id}-1"],
        }

    result = run_response(_packet(), complete, max_attempts=3)
    revenue = next(item for item in result["sections"] if item["department_id"] == "revenue")
    assert calls["revenue"] == 2
    assert revenue["disposition"] == "passed"
    assert revenue["attempts_used"] == 2
    assert result["outcome"] == "under_evaluation"


def test_attempt_limit_keeps_the_last_safe_draft() -> None:
    def complete(_system: str, user: str) -> dict:
        department_id = next(item for item in ("revenue", "clinical", "compliance") if f"department_id: {item}" in user)
        aspect = "" if department_id == "revenue" else next(
            section["key_aspects"][0]
            for section in _packet()["departments"]
            if section["department_id"] == department_id
        )
        return {
            "department_id": department_id,
            "section_title": department_id,
            "draft_content": _draft(department_id, aspect),
            "assumptions": [],
            "open_questions": [],
            "source_aspect_ids": [],
        }

    result = run_response(_packet(), complete, max_attempts=3)
    revenue = next(item for item in result["sections"] if item["department_id"] == "revenue")
    clinical = next(item for item in result["sections"] if item["department_id"] == "clinical")
    assert revenue["attempts_used"] == 3
    assert revenue["disposition"] == "needs_human_review"
    assert "work site" in revenue["draft_content"]
    assert clinical["disposition"] == "passed"
    assert result["outcome"] == "needs_human_review"


def test_phi_marker_is_withheld_and_not_saved() -> None:
    def complete(_system: str, user: str) -> dict:
        department_id = next(item for item in ("revenue", "clinical", "compliance") if f"department_id: {item}" in user)
        return {
            "department_id": department_id,
            "section_title": department_id,
            "draft_content": f"{EASY}{PHI_PATIENT_MARKER}",
            "assumptions": [],
            "open_questions": [],
            "source_aspect_ids": [],
        }

    result = run_response(_packet(), complete, max_attempts=1)
    blob = str(result)
    assert PHI_PATIENT_MARKER not in blob
    assert all(item["draft_content"].startswith("This section was withheld") for item in result["sections"])
