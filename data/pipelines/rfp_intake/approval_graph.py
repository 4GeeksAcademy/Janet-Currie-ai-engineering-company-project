"""One approval branch per department. The graph pauses on a real interrupt."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from pipelines.rfp_intake.approval_checkpoint import thread_id
from pipelines.rfp_intake.approval_contract import (
    MAX_ARBITRATION_ROUNDS,
    MAX_HUMAN_ROUNDS,
    ApprovalError,
    safe_decision,
    validate_comment,
    validate_decision,
)
from pipelines.rfp_intake.approval_state import BranchState
from pipelines.rfp_intake.approval_trace import trace_event
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER

_SAFE_UPDATE = {
    "content_version",
    "content_hash",
    "evaluation_summary",
    "conflict_triggers",
    "privacy_blocked",
    "hard_blocked",
    "allowed_decisions",
    "status",
    "proposed_population",
    "assumed_capacity",
    "resolution_action",
}


def _allowed(state: dict) -> list[str]:
    if state.get("status") == "rejected":
        return ["request_changes"]
    summary = state.get("evaluation_summary") or {}
    blocked = bool(state.get("privacy_blocked") or state.get("conflict_triggers") or summary.get("hard_blockers"))
    if blocked:
        return ["reject", "request_changes"]
    return ["approve", "reject", "request_changes"]


def _guard(state: BranchState) -> dict:
    triggers = list(state.get("conflict_triggers") or [])
    privacy = bool(state.get("privacy_blocked") or "phi-detected" in triggers)
    over_arbitration = bool(triggers) and int(state.get("arbitration_round") or 0) >= int(
        state.get("max_arbitration_rounds") or MAX_ARBITRATION_ROUNDS
    )
    over_human = int(state.get("revision_round") or 0) >= int(state.get("max_revision_rounds") or MAX_HUMAN_ROUNDS)
    if over_human and state.get("status") == "pending" and int(state.get("revision_round") or 0) > 0 and over_arbitration:
        status = "blocked"
    else:
        status = "blocked" if over_arbitration else ("rejected" if state.get("status") == "rejected" else "pending")
    if over_arbitration:
        status = "blocked"
    current = {
        **state,
        "privacy_blocked": privacy,
        "status": status,
        "conflict_triggers": triggers,
    }
    allowed = [] if status == "blocked" else _allowed(current)
    hard = bool(privacy or triggers or (state.get("evaluation_summary") or {}).get("hard_blockers"))
    return {
        "status": status,
        "privacy_blocked": privacy,
        "hard_blocked": hard,
        "allowed_decisions": allowed,
        "conflict_triggers": triggers,
        "block_reason": "revision_limit_reached" if status == "blocked" else state.get("block_reason") or "",
        "trace": [trace_event(current, "guard", "blocked" if status == "blocked" else "completed")],
    }


def _route_guard(state: BranchState) -> str:
    if state.get("status") == "blocked":
        return END
    return "wait"


def _wait(state: BranchState) -> dict:
    payload = {
        "ticket_id": state.get("ticket_id"),
        "department_id": state.get("department_id"),
        "approval_id": state.get("approval_id"),
        "content_version": state.get("content_version"),
        "content_hash": state.get("content_hash"),
        "evaluation_summary": state.get("evaluation_summary") or {},
        "allowed_decisions": list(state.get("allowed_decisions") or []),
        "conflict_triggers": list(state.get("conflict_triggers") or []),
    }
    decision = interrupt(payload)
    return {
        "pending_decision": decision if isinstance(decision, dict) else {},
        "trace": [trace_event(state, "interrupt", "interrupted")],
    }


def _apply(state: BranchState) -> dict:
    decision = state.get("pending_decision") or {}
    validate_decision({**state, "checkpoint_id": decision.get("checkpoint_id") or state.get("checkpoint_id")}, decision)
    event_id = str(decision.get("event_id"))
    applied = list(state.get("applied_event_ids") or [])
    if event_id in applied:
        return {"trace": [trace_event(state, "resume", "completed")]}
    kind = decision["decision"]
    actor_id = str(decision.get("actor_id") or "")
    base = {
        "decision_actor_id": actor_id,
        "decision_reason_code": decision.get("reason_code") or "",
        "applied_event_ids": applied + [event_id],
        "approval_version": int(state.get("approval_version") or 1) + 1,
        "decided_at": datetime.now(timezone.utc).isoformat(),
        "resolution_action": decision.get("resolution_action") or "",
        "proposed_population": decision.get("proposed_population"),
        "assumed_capacity": decision.get("assumed_capacity"),
    }
    if kind == "approve":
        status = "approved"
        allowed = list(state.get("allowed_decisions") or [])
    elif kind == "reject":
        status = "rejected"
        allowed = ["request_changes"]
    else:
        status = "revising"
        allowed = list(state.get("allowed_decisions") or [])
    traced = {**state, **base, "status": status, "allowed_decisions": allowed}
    node = {"approve": "approve", "reject": "reject", "request_changes": "request_changes"}[kind]
    return {
        **base,
        "status": status,
        "allowed_decisions": allowed,
        "trace": [
            trace_event(traced, "resume", "resumed", actor_type="human"),
            trace_event(traced, node, "completed", actor_type="human"),
        ],
    }


def _route_apply(state: BranchState) -> str:
    status = state.get("status")
    if status == "approved" or status == "blocked":
        return END
    if status == "revising":
        return "revise"
    return "wait"


def _revise(state: BranchState, reviser) -> dict:
    if int(state.get("revision_round") or 0) >= int(state.get("max_revision_rounds") or MAX_HUMAN_ROUNDS):
        blocked = {**state, "status": "blocked", "block_reason": "revision_limit_reached"}
        return {
            "status": "blocked",
            "block_reason": "revision_limit_reached",
            "allowed_decisions": [],
            "trace": [trace_event(blocked, "revise", "blocked")],
        }
    if state.get("conflict_triggers") and int(state.get("arbitration_round") or 0) >= int(
        state.get("max_arbitration_rounds") or MAX_ARBITRATION_ROUNDS
    ):
        blocked = {**state, "status": "blocked", "block_reason": "revision_limit_reached"}
        return {
            "status": "blocked",
            "block_reason": "revision_limit_reached",
            "allowed_decisions": [],
            "trace": [trace_event(blocked, "revise", "blocked")],
        }
    produced = reviser(dict(state), dict(state.get("pending_decision") or {})) or {}
    updates = {key: produced[key] for key in _SAFE_UPDATE if key in produced}
    triggers = list(updates.get("conflict_triggers", state.get("conflict_triggers") or []))
    arbitration_round = int(state.get("arbitration_round") or 0)
    if triggers:
        arbitration_round += 1
    revision_round = int(state.get("revision_round") or 0) + 1
    merged = {
        **state,
        **updates,
        "revision_round": revision_round,
        "arbitration_round": arbitration_round,
        "conflict_triggers": triggers,
        "status": "pending",
    }
    if arbitration_round > int(state.get("max_arbitration_rounds") or MAX_ARBITRATION_ROUNDS) or revision_round > int(
        state.get("max_revision_rounds") or MAX_HUMAN_ROUNDS
    ):
        merged["status"] = "blocked"
        merged["block_reason"] = "revision_limit_reached"
    return {
        **updates,
        "revision_round": revision_round,
        "arbitration_round": arbitration_round,
        "conflict_triggers": triggers,
        "status": merged["status"],
        "block_reason": merged.get("block_reason") or "",
        "hard_blocked": bool(merged.get("privacy_blocked") or triggers or (merged.get("evaluation_summary") or {}).get("hard_blockers")),
        "trace": [trace_event(merged, "revise", "blocked" if merged["status"] == "blocked" else "completed")],
    }


def _route_revise(state: BranchState) -> str:
    if state.get("status") == "blocked":
        return END
    return "guard"


def build_approval_graph(reviser, checkpointer):
    graph = StateGraph(BranchState)
    graph.add_node("guard", _guard)
    graph.add_node("wait", _wait)
    graph.add_node("apply", _apply)
    graph.add_node("revise", lambda state: _revise(state, reviser))
    graph.add_edge(START, "guard")
    graph.add_conditional_edges("guard", _route_guard, {"wait": "wait", END: END})
    graph.add_edge("wait", "apply")
    graph.add_conditional_edges("apply", _route_apply, {"revise": "revise", "wait": "wait", END: END})
    graph.add_conditional_edges("revise", _route_revise, {"guard": "guard", END: END})
    return graph.compile(checkpointer=checkpointer)


def _initial(section: dict, ticket_id: str) -> dict:
    summary = section.get("evaluation_summary") or {}
    privacy = bool(section.get("privacy_blocked"))
    triggers = list(section.get("conflict_triggers") or [])
    return {
        "ticket_id": ticket_id,
        "department_id": section["department_id"],
        "approval_id": section.get("approval_id") or uuid4().hex,
        "owner_user_id": section["owner_user_id"],
        "owner_name": section["owner"],
        "content_version": int(section.get("content_version") or 1),
        "content_hash": section["content_hash"],
        "evaluation_summary": summary,
        "revision_round": int(section.get("revision_round") or 0),
        "max_revision_rounds": MAX_HUMAN_ROUNDS,
        "arbitration_round": int(section.get("arbitration_round") or 0),
        "max_arbitration_rounds": MAX_ARBITRATION_ROUNDS,
        "approval_version": int(section.get("approval_version") or 1),
        "status": "pending",
        "hard_blocked": bool(privacy or triggers or summary.get("hard_blockers")),
        "privacy_blocked": privacy,
        "conflict_triggers": triggers,
        "allowed_decisions": [],
        "pending_decision": {},
        "applied_event_ids": [],
        "trace": [],
        "proposed_population": section.get("proposed_population"),
        "assumed_capacity": section.get("assumed_capacity"),
    }


def _view(graph, ticket_id: str, department_id: str) -> dict:
    config = {"configurable": {"thread_id": thread_id(ticket_id, department_id)}}
    snap = graph.get_state(config)
    interrupt_value = None
    if snap.tasks and snap.tasks[0].interrupts:
        interrupt_value = snap.tasks[0].interrupts[0].value
    checkpoint_id = snap.config.get("configurable", {}).get("checkpoint_id", "")
    values = dict(snap.values or {})
    if checkpoint_id:
        values["checkpoint_id"] = checkpoint_id
    return {
        "thread_id": thread_id(ticket_id, department_id),
        "checkpoint_id": checkpoint_id,
        "interrupted": bool(snap.next),
        "interrupt": interrupt_value,
        "values": values,
    }


def start_branches(handoff: dict, checkpointer, reviser) -> dict[str, dict]:
    graph = build_approval_graph(reviser, checkpointer)
    ticket_id = handoff["ticket_id"]
    views = {}
    for section in handoff["sections"]:
        department_id = section["department_id"]
        config = {"configurable": {"thread_id": thread_id(ticket_id, department_id)}}
        existing = graph.get_state(config)
        if existing.values.get("ticket_id"):
            views[department_id] = _view(graph, ticket_id, department_id)
            continue
        graph.invoke(_initial(section, ticket_id), config)
        views[department_id] = _view(graph, ticket_id, department_id)
    return views


def resume_branch(handoff_ticket: str, department_id: str, decision: dict, checkpointer, reviser) -> dict:
    if department_id not in DEPARTMENT_ORDER:
        raise ApprovalError("department")
    graph = build_approval_graph(reviser, checkpointer)
    config = {"configurable": {"thread_id": thread_id(handoff_ticket, department_id)}}
    snap = graph.get_state(config)
    values = dict(snap.values or {})
    if not values:
        raise ApprovalError("missing_branch")
    checkpoint_id = snap.config.get("configurable", {}).get("checkpoint_id", "")
    values["checkpoint_id"] = checkpoint_id
    event_id = str(decision.get("event_id") or "")
    if event_id and event_id in (values.get("applied_event_ids") or []):
        return _view(graph, handoff_ticket, department_id)
    if not snap.next:
        if values.get("status") == "approved" and decision.get("decision") == "approve":
            return _view(graph, handoff_ticket, department_id)
        raise ApprovalError("conflict")
    incoming = dict(decision)
    incoming["checkpoint_id"] = incoming.get("checkpoint_id") or checkpoint_id
    summary = values.get("evaluation_summary") or {}
    if incoming.get("decision") == "approve" and not summary.get("overall_pass"):
        validate_comment(incoming.get("comment"), required=True)
        incoming["advisory_justified"] = True
    validate_decision(values, incoming)
    graph.invoke(Command(resume=safe_decision(incoming)), config)
    return _view(graph, handoff_ticket, department_id)


def restart_branch(section: dict, ticket_id: str, checkpointer, reviser) -> dict:
    """Open a fresh interrupt on the same thread after an approval is invalidated."""

    graph = build_approval_graph(reviser, checkpointer)
    department_id = section["department_id"]
    config = {"configurable": {"thread_id": thread_id(ticket_id, department_id)}}
    graph.invoke(_initial(section, ticket_id), config)
    return _view(graph, ticket_id, department_id)
