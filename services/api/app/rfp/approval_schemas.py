"""HTTP contracts for Part 3 approvals."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class DecisionRequest(BaseModel):
    decision: str
    content_version: int
    content_hash: str | None = None
    checkpoint_id: str | None = None
    approval_version: int | None = None
    reason_code: str | None = None
    comment: str | None = None
    resolution_action: str | None = None
    proposed_population: int | None = None
    assumed_capacity: int | None = None


class ApprovalStatusItem(BaseModel):
    department_id: str
    status: str


class ApprovalWorkflowAccepted(BaseModel):
    ticket_id: str
    status: str
    processing_state: str
    part2_ready: bool = False
    approvals: list[ApprovalStatusItem] = Field(default_factory=list)


class DecisionAccepted(BaseModel):
    ticket_id: str
    department_id: str
    status: str
    processing_state: str
    content_version: int


class ConflictView(BaseModel):
    trigger_id: str
    arbiter_name: str
    arbiter_department_id: str
    affected_departments: list[str] = Field(default_factory=list)
    allowed_actions: list[str] = Field(default_factory=list)
    round_number: int = 0
    status: str
    can_resolve: bool = False


class ApprovalView(BaseModel):
    department_id: str
    status: str
    owner_name: str
    content_version: int | None = None
    revision_rounds: int = 0
    can_decide: bool = False
    allowed_decisions: list[str] = Field(default_factory=list)
    hard_blocked: bool = False
    evaluation_summary: dict = Field(default_factory=dict)
    conflicts: list[ConflictView] = Field(default_factory=list)


class FinalDocumentMeta(BaseModel):
    final_document_id: str
    currency: str
    generated_at: datetime
    available: bool = False


class TraceEventView(BaseModel):
    sequence: int
    node_name: str
    status: str
    department_id: str | None = None
    actor_type: str
    created_at: datetime


class WorkflowTraceResponse(BaseModel):
    ticket_id: str
    events: list[TraceEventView]


class FinalDocumentResponse(BaseModel):
    ticket_id: str
    final_document_id: str
    currency: str
    rendered_markdown: str
    content_hash: str
    generated_at: datetime
