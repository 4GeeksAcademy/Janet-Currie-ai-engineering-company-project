"""SQLModel tables for RFP intake. Later-part columns stay empty in Part 1."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RfpTicket(SQLModel, table=True):
    __tablename__ = "rfp_ticket"

    ticket_id: str = Field(primary_key=True, max_length=64)
    rfp_id: str | None = Field(default=None, max_length=64, index=True)
    status: str = Field(default="analyzing", max_length=32, index=True)
    processing_state: str = Field(default="queued", max_length=32, index=True)
    raw_pdf_path: str = Field(max_length=255)
    task_id: str | None = Field(default=None, max_length=255)
    outcome_reason_code: str | None = Field(default=None, max_length=64)
    contains_phi: bool = Field(default=False)
    requires_compliance_review: bool = Field(default=False)
    intake_summary: dict | None = Field(default=None, sa_column=Column(JSON))
    created_by_user_id: str = Field(max_length=64, index=True)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class RfpMetadataRecord(SQLModel, table=True):
    __tablename__ = "rfp_metadata"

    rfp_id: str = Field(primary_key=True, max_length=64)
    ticket_id: str = Field(foreign_key="rfp_ticket.ticket_id", unique=True, index=True)
    client_name: str | None = None
    client_country: str | None = Field(default=None, max_length=8)
    program_type: str | None = Field(default=None, max_length=64)
    covered_population: int | None = None
    deadline: str | None = Field(default=None, max_length=64)
    budget_range: str | None = None
    departments_needed: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    currency: str | None = Field(default=None, max_length=8)
    flesch_reading_ease: float | None = None
    flesch_kincaid_grade: float | None = None
    gunning_fog: float | None = None
    word_count: int | None = None
    sentence_count: int | None = None
    character_count: int | None = None
    page_count: int | None = None
    metric_status: str | None = Field(default=None, max_length=64)
    classification_confidence: float | None = None
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    draft_content: str | None = None
    evaluation_results: dict | None = Field(default=None, sa_column=Column(JSON))
    approval_status: str | None = Field(default=None, max_length=32)
    approver: str | None = None
    approved_at: datetime | None = None


class RfpDepartmentSection(SQLModel, table=True):
    __tablename__ = "rfp_department_section"
    __table_args__ = (UniqueConstraint("ticket_id", "department_id"),)

    id: int | None = Field(default=None, primary_key=True)
    ticket_id: str = Field(foreign_key="rfp_ticket.ticket_id", index=True)
    department_id: str = Field(max_length=32)
    owner_name: str = Field(max_length=120)
    key_aspects: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    open_questions: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    source_references: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    contains_phi: bool = Field(default=False)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)
    draft_content: str | None = None
    evaluation_results: dict | None = Field(default=None, sa_column=Column(JSON))
    approval_status: str | None = Field(default=None, max_length=32)
    approver: str | None = None
    approved_at: datetime | None = None


class RfpSectionEvaluation(SQLModel, table=True):
    __tablename__ = "rfp_section_evaluation"
    __table_args__ = (UniqueConstraint("department_section_id", "attempt_number"),)

    id: int | None = Field(default=None, primary_key=True)
    department_section_id: int = Field(foreign_key="rfp_department_section.id", index=True)
    ticket_id: str = Field(max_length=64, index=True)
    department_id: str = Field(max_length=32)
    attempt_number: int
    evaluation: dict = Field(sa_column=Column(JSON))
    feedback: str = Field(default="", max_length=2000)
    created_at: datetime = Field(default_factory=utcnow)


class RfpApproverAssignment(SQLModel, table=True):
    """Maps a fixed department to an existing TinyDB user id. No email or password."""

    __tablename__ = "rfp_approver_assignment"

    department_id: str = Field(primary_key=True, max_length=32)
    expected_user_id: str = Field(max_length=64, index=True)
    display_name: str = Field(max_length=120)
    active: bool = Field(default=True)
    configured_at: datetime = Field(default_factory=utcnow)


class RfpContentVersion(SQLModel, table=True):
    __tablename__ = "rfp_content_version"
    __table_args__ = (UniqueConstraint("ticket_id", "department_id", "version"),)

    id: int | None = Field(default=None, primary_key=True)
    ticket_id: str = Field(foreign_key="rfp_ticket.ticket_id", index=True)
    department_id: str = Field(max_length=32)
    version: int
    content_hash: str = Field(max_length=64)
    draft_content: str
    evaluation: dict = Field(default_factory=dict, sa_column=Column(JSON))
    clinical_capacity: int | None = None
    proposed_population: int | None = None
    created_at: datetime = Field(default_factory=utcnow)


class RfpDepartmentApproval(SQLModel, table=True):
    __tablename__ = "rfp_department_approval"
    __table_args__ = (UniqueConstraint("ticket_id", "department_id"),)

    approval_id: str = Field(primary_key=True, max_length=64)
    ticket_id: str = Field(foreign_key="rfp_ticket.ticket_id", index=True)
    department_id: str = Field(max_length=32)
    expected_approver_user_id: str = Field(max_length=64)
    expected_approver_name: str = Field(max_length=120)
    status: str = Field(default="pending", max_length=32)
    content_version: int = Field(default=1)
    content_hash: str = Field(default="", max_length=64)
    checkpoint_thread_id: str = Field(default="", max_length=160)
    checkpoint_id: str = Field(default="", max_length=80)
    decision_by_user_id: str | None = Field(default=None, max_length=64)
    decision_reason_code: str | None = Field(default=None, max_length=64)
    decision_comment: str | None = Field(default=None, max_length=500)
    decided_at: datetime | None = None
    revision_rounds: int = Field(default=0)
    max_revision_rounds: int = Field(default=2)
    version: int = Field(default=1)
    created_at: datetime = Field(default_factory=utcnow)
    updated_at: datetime = Field(default_factory=utcnow)


class RfpApprovalEvent(SQLModel, table=True):
    __tablename__ = "rfp_approval_event"

    event_id: str = Field(primary_key=True, max_length=64)
    approval_id: str = Field(max_length=64, index=True)
    ticket_id: str = Field(max_length=64, index=True)
    department_id: str = Field(max_length=32)
    event_type: str = Field(max_length=64)
    actor_type: str = Field(max_length=16)
    actor_id: str = Field(default="", max_length=64)
    reason_code: str | None = Field(default=None, max_length=64)
    comment: str | None = Field(default=None, max_length=500)
    content_version: int | None = None
    content_hash: str | None = Field(default=None, max_length=64)
    resolution_action: str | None = Field(default=None, max_length=64)
    proposed_population: int | None = None
    assumed_capacity: int | None = None
    created_at: datetime = Field(default_factory=utcnow)


class RfpArbitrationCase(SQLModel, table=True):
    __tablename__ = "rfp_arbitration_case"

    case_id: str = Field(primary_key=True, max_length=64)
    ticket_id: str = Field(max_length=64, index=True)
    trigger_id: str = Field(max_length=64)
    affected_departments: list[str] = Field(default_factory=list, sa_column=Column(JSON))
    arbiter_department_id: str = Field(max_length=32)
    arbiter_user_id: str = Field(default="", max_length=64)
    status: str = Field(default="open", max_length=32)
    resolution_action: str | None = Field(default=None, max_length=64)
    round_number: int = Field(default=0)
    max_rounds: int = Field(default=2)
    proposed_population: int | None = None
    assumed_capacity: int | None = None
    opened_at: datetime = Field(default_factory=utcnow)
    resolved_at: datetime | None = None


class RfpWorkflowTrace(SQLModel, table=True):
    __tablename__ = "rfp_workflow_trace"

    event_id: str = Field(primary_key=True, max_length=64)
    ticket_id: str = Field(max_length=64, index=True)
    run_id: str = Field(max_length=64, index=True)
    thread_id: str = Field(default="", max_length=160)
    checkpoint_id: str = Field(default="", max_length=80)
    sequence: int
    node_name: str = Field(max_length=64)
    actor_type: str = Field(max_length=16)
    actor_id: str = Field(default="", max_length=64)
    department_id: str | None = Field(default=None, max_length=32)
    input_refs: dict = Field(default_factory=dict, sa_column=Column(JSON))
    output_refs: dict = Field(default_factory=dict, sa_column=Column(JSON))
    status: str = Field(max_length=32)
    created_at: datetime = Field(default_factory=utcnow)


class RfpFinalDocument(SQLModel, table=True):
    __tablename__ = "rfp_final_document"

    final_document_id: str = Field(primary_key=True, max_length=64)
    ticket_id: str = Field(foreign_key="rfp_ticket.ticket_id", unique=True, index=True)
    sections: list[dict] = Field(default_factory=list, sa_column=Column(JSON))
    currency: str = Field(max_length=8)
    rendered_markdown: str
    content_hash: str = Field(max_length=64)
    generated_at: datetime = Field(default_factory=utcnow)
    created_by: str = Field(default="rfp_approval_workflow", max_length=64)
