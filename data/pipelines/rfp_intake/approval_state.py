"""Safe branch state. Draft text, prompts, and model output stay out of this map."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class BranchState(TypedDict, total=False):
    ticket_id: str
    department_id: str
    approval_id: str
    owner_user_id: str
    owner_name: str
    content_version: int
    content_hash: str
    evaluation_summary: dict
    revision_round: int
    max_revision_rounds: int
    arbitration_round: int
    max_arbitration_rounds: int
    approval_version: int
    status: str
    hard_blocked: bool
    privacy_blocked: bool
    conflict_triggers: list[str]
    allowed_decisions: list[str]
    pending_decision: dict
    applied_event_ids: list[str]
    decision_actor_id: str
    decision_reason_code: str
    resolution_action: str
    proposed_population: int
    assumed_capacity: int
    decided_at: str
    block_reason: str
    trace: Annotated[list[dict], operator.add]
