"""Sanitized workflow trace events. Comments and drafts stay in their own records."""

from __future__ import annotations

from datetime import datetime, timezone


def trace_event(state: dict, node_name: str, status: str, *, actor_type: str = "system") -> dict:
    actor_id = "system"
    if actor_type == "human":
        actor_id = str(state.get("decision_actor_id") or "")
    return {
        "node_name": node_name,
        "status": status,
        "ticket_id": state.get("ticket_id"),
        "department_id": state.get("department_id"),
        "content_version": state.get("content_version"),
        "content_hash": state.get("content_hash"),
        "actor_type": actor_type,
        "actor_id": actor_id,
        "reason_code": state.get("block_reason") or state.get("decision_reason_code") or "",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
