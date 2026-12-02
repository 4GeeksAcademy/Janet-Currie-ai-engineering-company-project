"""Part 2 graph state. Draft text stays in the running graph and is not checkpointed."""

from __future__ import annotations

import operator
from typing import Annotated, TypedDict


class ResponseState(TypedDict, total=False):
    ticket_id: str
    max_attempts: int
    departments: list
    work: dict
    section_results: Annotated[list, operator.add]
    handoff: dict | None
    outcome: str
    error_code: str | None


class DepartmentState(TypedDict, total=False):
    work: dict
    max_attempts: int
    attempt: int
    feedback: str
    draft_text: str
    safe_draft: str
    title: str
    phi_hit: bool
    contains_phi: bool
    evaluator_results: Annotated[list, operator.add]
    history: Annotated[list, operator.add]
    evaluation: dict
    disposition: str
    kind: str
