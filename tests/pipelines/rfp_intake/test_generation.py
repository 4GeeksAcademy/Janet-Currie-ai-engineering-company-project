"""Department generators stay inside their own handoff."""

from pipelines.rfp_intake.generation import generate_section, generator_prompt
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER


def _work(department_id: str = "revenue") -> dict:
    return {
        "department_id": department_id,
        "owner": "Tom Callahan",
        "client_country": "US",
        "currency": "USD",
        "aspects": [{"id": "revenue-1", "text": "twelve month renewal option"}],
        "open_questions": ["What is the budget?"],
    }


def test_generator_prompt_has_aspects_and_no_pdf() -> None:
    _system, user = generator_prompt(_work(), attempt=1, feedback="")
    assert "revenue-1" in user
    assert "twelve month renewal option" in user
    assert PHI_PATIENT_MARKER not in user
    assert "%PDF" not in user
    assert "safe_markdown" not in user


def test_each_department_returns_its_own_text() -> None:
    def complete(_system: str, user: str) -> dict:
        department_id = next(
            item for item in ("revenue", "clinical", "compliance") if f"department_id: {item}" in user
        )
        return {
            "department_id": department_id,
            "section_title": "Section",
            "draft_content": f"The {department_id} section states the known facts and leaves the price open.",
            "assumptions": [],
            "open_questions": ["What is the budget?"],
            "source_aspect_ids": [f"{department_id}-1"],
        }

    for department_id in ("revenue", "clinical", "compliance"):
        work = _work(department_id)
        draft = generate_section(work, attempt=1, feedback="", complete=complete)
        assert draft.department_id == department_id
        assert draft.draft_content
