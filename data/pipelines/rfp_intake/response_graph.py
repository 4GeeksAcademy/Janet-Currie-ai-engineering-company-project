"""Part 2 map. Departments run in parallel, and each section's evaluators run in parallel."""

from __future__ import annotations

from datetime import datetime, timezone

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from pipelines.rfp_intake.evaluation import (
    aggregate_evaluators,
    assess_compliance,
    assess_readability,
    assess_relevance,
)
from pipelines.rfp_intake.feedback import build_feedback
from pipelines.rfp_intake.generation import generate_section
from pipelines.rfp_intake.guidelines import WITHHELD_DRAFT, attempt_limit
from pipelines.rfp_intake.privacy import inspect_text
from pipelines.rfp_intake.response_state import DepartmentState, ResponseState
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER, DEPARTMENTS


def source_text(work: dict) -> str:
    parts = [
        str(work.get("client_name") or ""),
        str(work.get("client_country") or ""),
        str(work.get("currency") or ""),
        str(work.get("program_type") or ""),
        str(work.get("covered_population") or ""),
        str(work.get("deadline") or ""),
        str(work.get("budget_range") or ""),
    ]
    parts.extend(item["text"] for item in work.get("aspects") or [])
    parts.extend(work.get("open_questions") or [])
    return "\n".join(parts)


def _generate(state: DepartmentState, complete) -> dict:
    draft = generate_section(
        state["work"],
        attempt=int(state.get("attempt") or 1),
        feedback=state.get("feedback") or "",
        complete=complete,
    )
    return {
        "draft_text": draft.draft_content,
        "title": draft.section_title,
        "phi_hit": False,
    }


def _privacy(state: DepartmentState) -> dict:
    decision = inspect_text(state.get("draft_text") or "")
    if decision.contains_phi:
        return {
            "phi_hit": True,
            "contains_phi": True,
            "draft_text": "",
            "feedback": "Remove protected information. Rule HC-PHI-001.",
        }
    return {"phi_hit": False, "contains_phi": False, "safe_draft": state.get("draft_text") or ""}


def _ready(state: DepartmentState) -> dict:
    del state
    return {}


def _after_privacy(state: DepartmentState) -> str:
    if state.get("phi_hit"):
        if int(state.get("attempt") or 1) < int(state.get("max_attempts") or 1):
            return "retry"
        return "finalize"
    return "evaluate"


def _fan_evaluators(state: DepartmentState):
    shared = {
        "draft_text": state.get("safe_draft") or "",
        "attempt": state.get("attempt") or 1,
        "work": state.get("work") or {},
    }
    return [Send("evaluator", {**shared, "kind": kind}) for kind in ("readability", "relevance", "compliance")]


def _evaluator(state: DepartmentState) -> dict:
    kind = state.get("kind")
    draft = state.get("draft_text") or ""
    work = state.get("work") or {}
    source = source_text(work)
    if kind == "readability":
        body = assess_readability(draft)
    elif kind == "relevance":
        body = assess_relevance(draft, work.get("aspects") or [], source)
    else:
        body = assess_compliance(
            draft,
            department_id=work.get("department_id", ""),
            country=work.get("client_country"),
            source=source,
        )
    return {
        "evaluator_results": [
            {"kind": kind, "attempt_number": state.get("attempt") or 1, "body": body}
        ]
    }


def _aggregate(state: DepartmentState) -> dict:
    attempt = int(state.get("attempt") or 1)
    evaluation = aggregate_evaluators(list(state.get("evaluator_results") or []), attempt=attempt)
    evaluation["feedback_for_generator"] = build_feedback(evaluation)
    evaluation["evaluated_at"] = datetime.now(timezone.utc).isoformat()
    return {
        "evaluation": evaluation,
        "feedback": evaluation["feedback_for_generator"],
        "history": [evaluation],
    }


def _after_aggregate(state: DepartmentState) -> str:
    evaluation = state.get("evaluation") or {}
    if evaluation.get("overall_pass"):
        return "finalize"
    if int(state.get("attempt") or 1) < int(state.get("max_attempts") or 1):
        return "retry"
    return "finalize"


def _retry(state: DepartmentState) -> dict:
    return {"attempt": int(state.get("attempt") or 1) + 1, "phi_hit": False, "contains_phi": False}


def _finalize(state: DepartmentState) -> dict:
    evaluation = state.get("evaluation") or {}
    passed = bool(evaluation.get("overall_pass")) and not state.get("phi_hit")
    draft = state.get("safe_draft") or ""
    if state.get("phi_hit") or not draft:
        draft = WITHHELD_DRAFT
    disposition = "passed" if passed else "needs_human_review"
    if not evaluation:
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
            "feedback_for_generator": state.get("feedback") or "",
            "attempt_number": state.get("attempt") or 1,
        }
    return {
        "disposition": disposition,
        "safe_draft": draft,
        "evaluation": evaluation,
        "contains_phi": bool(state.get("phi_hit")),
    }


def _section_payload(state: DepartmentState) -> dict:
    work = state.get("work") or {}
    history = list(state.get("history") or [])
    evaluation = state.get("evaluation") or {}
    if not history and evaluation:
        history = [evaluation]
    return {
        "department_id": work.get("department_id"),
        "owner": work.get("owner"),
        "draft_content": state.get("safe_draft") or WITHHELD_DRAFT,
        "evaluation": evaluation,
        "history": history,
        "attempts_used": int(state.get("attempt") or 1),
        "disposition": state.get("disposition") or "needs_human_review",
        "contains_phi": bool(state.get("contains_phi")),
        "max_generation_attempts": int(state.get("max_attempts") or 1),
    }


def build_department_graph(complete):
    graph = StateGraph(DepartmentState)
    graph.add_node("generate", lambda state: _generate(state, complete))
    graph.add_node("privacy", _privacy)
    graph.add_node("evaluate", _ready)
    graph.add_node("evaluator", _evaluator)
    graph.add_node("aggregate", _aggregate)
    graph.add_node("retry", _retry)
    graph.add_node("finalize", _finalize)
    graph.add_edge(START, "generate")
    graph.add_edge("generate", "privacy")
    graph.add_conditional_edges(
        "privacy",
        _after_privacy,
        {"evaluate": "evaluate", "retry": "retry", "finalize": "finalize"},
    )
    graph.add_conditional_edges("evaluate", _fan_evaluators, ["evaluator"])
    graph.add_edge("evaluator", "aggregate")
    graph.add_conditional_edges(
        "aggregate",
        _after_aggregate,
        {"finalize": "finalize", "retry": "retry"},
    )
    graph.add_edge("retry", "generate")
    graph.add_edge("finalize", END)
    return graph.compile()


def _run_department(state: ResponseState, complete) -> dict:
    limit = attempt_limit(state.get("max_attempts"))
    work = state.get("work") or {}
    result = build_department_graph(complete).invoke(
        {
            "work": work,
            "max_attempts": limit,
            "attempt": 1,
            "feedback": "",
            "safe_draft": "",
            "evaluator_results": [],
            "history": [],
        }
    )
    return {"section_results": [_section_payload(result)]}


def _fan_departments(state: ResponseState):
    limit = attempt_limit(state.get("max_attempts"))
    pending = [
        work
        for work in state.get("departments") or []
        if (work.get("generation_status") or "") != "passed"
    ]
    if not pending:
        return END
    return [Send("department", {"work": work, "max_attempts": limit}) for work in pending]


def _assemble(state: ResponseState) -> dict:
    by_id = {item["department_id"]: item for item in state.get("section_results") or []}
    ordered = [by_id[department_id] for department_id in DEPARTMENT_ORDER if department_id in by_id]
    disposition = (
        "needs_human_review"
        if any(item["disposition"] != "passed" for item in ordered)
        else "under_evaluation"
    )
    return {"handoff": {"sections": ordered}, "outcome": disposition}


def build_response_graph(complete):
    graph = StateGraph(ResponseState)
    graph.add_node("route", lambda state: {})
    graph.add_node("department", lambda state: _run_department(state, complete))
    graph.add_node("assemble", _assemble)
    graph.add_edge(START, "route")
    graph.add_conditional_edges("route", _fan_departments, ["department"])
    graph.add_edge("department", "assemble")
    graph.add_edge("assemble", END)
    return graph.compile()


def run_response(packet: dict, complete, *, max_attempts: int | None = None) -> dict:
    limit = attempt_limit(max_attempts)
    works = []
    for department_id in DEPARTMENT_ORDER:
        match = next(item for item in packet["departments"] if item["department_id"] == department_id)
        works.append({**_shared(packet), **match, "department_id": department_id})
    state = build_response_graph(complete).invoke(
        {
            "ticket_id": packet["ticket_id"],
            "max_attempts": limit,
            "departments": works,
            "section_results": [],
        }
    )
    return {
        "outcome": state.get("outcome"),
        "handoff": state.get("handoff"),
        "sections": list(state.get("section_results") or []),
    }


def _shared(packet: dict) -> dict:
    return {
        "rfp_id": packet.get("rfp_id"),
        "client_name": packet.get("client_name"),
        "client_country": packet.get("client_country"),
        "currency": packet.get("currency"),
        "program_type": packet.get("program_type"),
        "covered_population": packet.get("covered_population"),
        "deadline": packet.get("deadline"),
        "budget_range": packet.get("budget_range"),
    }


def owner_for(department_id: str) -> str:
    return DEPARTMENTS[department_id]["owner"]
