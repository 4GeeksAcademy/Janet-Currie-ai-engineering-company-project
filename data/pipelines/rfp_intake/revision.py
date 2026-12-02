"""Revise one department with the Part 2 generator and evaluators."""

from __future__ import annotations

from pipelines.rfp_intake.approval_contract import content_hash, evaluation_summary
from pipelines.rfp_intake.evaluation import assess_compliance, assess_readability, assess_relevance, overall_pass
from pipelines.rfp_intake.generation import generate_section
from pipelines.rfp_intake.guidelines import WITHHELD_DRAFT
from pipelines.rfp_intake.privacy import inspect_text
from pipelines.rfp_intake.response_graph import source_text


def evaluate_draft(draft: str, work: dict) -> tuple[str, dict, bool]:
    privacy = inspect_text(draft)
    if privacy.contains_phi:
        evaluation = {
            "readability": {"pass": False, "score": None, "metric": "flesch_reading_ease", "details": []},
            "relevance": {"pass": False, "missing_aspects": [], "unsupported_claims": []},
            "compliance": {
                "pass": False,
                "rule_ids": ["HC-PHI-001"],
                "violations": [{"rule_id": "HC-PHI-001", "message": "Protected information was detected."}],
                "contains_phi": True,
            },
            "overall_pass": False,
            "contains_phi": True,
        }
        return WITHHELD_DRAFT, evaluation, True
    readability = assess_readability(draft)
    relevance = assess_relevance(draft, work.get("aspects") or [], source_text(work))
    compliance = assess_compliance(
        draft,
        department_id=work.get("department_id") or "",
        country=work.get("client_country"),
        source=source_text(work),
    )
    passed = overall_pass(readability, relevance, compliance)
    evaluation = {
        "readability": readability,
        "relevance": relevance,
        "compliance": compliance,
        "overall_pass": passed,
        "contains_phi": False,
    }
    return draft, evaluation, False


def revise_section(work: dict, *, feedback: str, complete) -> dict:
    draft = generate_section(work, attempt=1, feedback=feedback, complete=complete)
    text, evaluation, phi = evaluate_draft(draft.draft_content, work)
    summary = evaluation_summary(evaluation, disposition="passed" if evaluation.get("overall_pass") else "needs_human_review")
    return {
        "department_id": work["department_id"],
        "draft_content": text,
        "content_hash": content_hash(text),
        "evaluation": evaluation,
        "evaluation_summary": summary,
        "privacy_blocked": phi,
        "contains_phi": phi,
    }
