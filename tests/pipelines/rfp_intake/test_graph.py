"""Graph routing for the three intake outcomes."""

from __future__ import annotations

import json
import re

import pytest

from pipelines.rfp_intake.llm import parse_model_json
from pipelines.rfp_intake.service import run_intake
from pipelines.rfp_intake.workers import WORKER_SYSTEM
from rfp_fixtures import MEDFLOW, MERIDIAN, complete_for


def test_graph_completes_only_after_three_workstreams() -> None:
    result = run_intake(
        ticket_id="graph-1",
        raw_pdf_path="",
        markdown=MERIDIAN,
        complete=complete_for(MERIDIAN),
    )
    assert result.outcome == "intake_complete"
    assert result.handoff["contains_phi"] is False
    assert len(result.handoff["departments"]) == 3


def test_graph_stops_vendor_pitch_before_workers() -> None:
    result = run_intake(
        ticket_id="graph-2",
        raw_pdf_path="",
        markdown=MEDFLOW,
        complete=complete_for(MEDFLOW),
    )
    assert result.outcome == "discarded"
    assert result.reason_code == "not_an_rfp"
    assert result.handoff is None


@pytest.mark.parametrize(
    ("failure", "logged_detail"),
    [
        ("invalid_json", "stage=department department=revenue reason=invalid_json"),
        ("wrong_department_id", "stage=department department=revenue reason=wrong_department_id"),
        ("bad_list", "stage=department department=revenue reason=invalid_department_schema"),
        ("unsupported_fact", "stage=handoff department=- reason=unsupported_fact"),
    ],
)
def test_graph_diagnoses_failed_intake_without_logging_content(caplog, failure, logged_detail) -> None:
    scripted = complete_for(MERIDIAN)
    private_text = "PRIVATE_OUTPUT_TEST_SENTINEL"

    def complete(system: str, user: str) -> dict:
        if system != WORKER_SYSTEM["revenue"]:
            return scripted(system, user)
        if failure == "invalid_json":
            return parse_model_json(private_text)
        if failure == "wrong_department_id":
            return {"department_id": "clinical", "key_aspects": [private_text]}
        if failure == "bad_list":
            return {
                "department_id": "revenue",
                "key_aspects": {"pricing": private_text},
                "source_references": [{"quote": private_text}],
            }
        return {"department_id": "revenue", "key_aspects": [f"{private_text} $987,654"]}

    result = run_intake(ticket_id="graph-failure", raw_pdf_path="", markdown=MERIDIAN, complete=complete)

    assert result.outcome == "failed"
    assert result.reason_code == "processing_failed"
    assert result.handoff is None
    assert f"ticket_id=graph-failure {logged_detail}" in caplog.text
    assert private_text not in caplog.text
    assert "Meridian Manufacturing" not in caplog.text


def test_meridian_worker_prompts_define_the_required_json_shape() -> None:
    scripted = complete_for(MERIDIAN)
    prompts = {prompt: department for department, prompt in WORKER_SYSTEM.items()}

    def complete(system: str, user: str) -> dict:
        department = prompts.get(system)
        if department:
            example = re.search(r"\{[^{}]+\}", system)
            assert example is not None
            assert json.loads(example.group()) == {
                "department_id": department,
                "key_aspects": [],
                "open_questions": [],
                "source_references": [],
            }
            assert "only plain strings" in system
        return scripted(system, user)

    result = run_intake(ticket_id="graph-json-contract", raw_pdf_path="", markdown=MERIDIAN, complete=complete)
    assert result.outcome == "intake_complete"
    assert len(result.departments) == 3
