"""Department generators stay inside their own handoff."""

import json
import re
import traceback

import pytest

from pipelines.rfp_intake.generation import generate_section, generator_prompt
from pipelines.rfp_intake.llm import ModelCallError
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


@pytest.mark.parametrize("department_id", ["revenue", "clinical", "compliance"])
def test_each_department_returns_its_own_text(department_id: str) -> None:
    def complete(system: str, user: str) -> dict:
        # Without a response contract, the live provider omitted all required top-level fields.
        example = re.search(r"\{[^{}]+\}", system)
        if example is None:
            return {"proposal": {"title": "Section", "body": "The known facts."}}
        payload = json.loads(example.group())
        assert payload["department_id"] == department_id
        assert f"department_id: {department_id}" in user
        return {
            **payload,
            "section_title": "Section",
            "draft_content": f"The {department_id} section states the known facts and leaves the price open.",
            "open_questions": ["What is the budget?"],
            "source_aspect_ids": [f"{department_id}-1"],
        }

    draft = generate_section(_work(department_id), attempt=1, feedback="", complete=complete)
    assert draft.department_id == department_id
    assert draft.draft_content.startswith(f"The {department_id} section")


def test_malformed_draft_is_rejected_without_exposing_model_text(caplog) -> None:
    sentinel = "PRIVATE_DRAFT_SENTINEL"
    with pytest.raises(ModelCallError) as failure:
        generate_section(
            _work(), attempt=1, feedback="", complete=lambda *_args: {"proposal": sentinel}
        )

    assert failure.value.detail_code == "invalid_draft_schema"
    assert not failure.value.retryable
    assert "rfp_draft_schema_invalid department=revenue attempt=1" in caplog.text
    assert sentinel not in caplog.text
    assert sentinel not in "".join(traceback.format_exception(failure.value))
