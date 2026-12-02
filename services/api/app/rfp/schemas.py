"""HTTP contracts for RFP tickets. Raw paths and document text stay off these models."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field

from app.rfp.approval_schemas import ApprovalView, FinalDocumentMeta


class TicketAccepted(BaseModel):
    ticket_id: str
    status: str
    processing_state: str
    part2_ready: bool = False


class TicketSummary(BaseModel):
    ticket_id: str
    status: str
    processing_state: str
    client_name: str | None = None
    client_country: str | None = None
    program_type: str | None = None
    outcome_reason_code: str | None = None
    passed_sections: int = 0
    review_sections: int = 0
    created_at: datetime
    updated_at: datetime


class TicketListResponse(BaseModel):
    items: list[TicketSummary]
    limit: int
    offset: int


class ReadabilityView(BaseModel):
    flesch_reading_ease: float | None = None
    flesch_kincaid_grade: float | None = None
    gunning_fog: float | None = None
    word_count: int | None = None
    sentence_count: int | None = None
    character_count: int | None = None
    page_count: int | None = None
    metric_status: str | None = None


class MetadataView(BaseModel):
    rfp_id: str
    client_name: str | None = None
    client_country: str | None = None
    program_type: str | None = None
    covered_population: int | None = None
    deadline: str | None = None
    budget_range: str | None = None
    departments_needed: list[str] = Field(default_factory=list)
    currency: str | None = None
    classification_confidence: float | None = None
    readability: ReadabilityView


class DepartmentView(BaseModel):
    department_id: str
    department_name: str
    owner_name: str
    key_aspects: list[str] = Field(default_factory=list)
    open_questions: list[str] = Field(default_factory=list)
    draft_content: str | None = None
    generation_status: str | None = None
    generation_attempts: int | None = None
    evaluation: dict | None = None


class TicketDetail(BaseModel):
    ticket_id: str
    status: str
    processing_state: str
    outcome_reason_code: str | None = None
    message: str
    part2_ready: bool = False
    contains_phi: bool
    requires_compliance_review: bool
    metadata: MetadataView | None = None
    departments: list[DepartmentView] = Field(default_factory=list)
    approvals: list[ApprovalView] = Field(default_factory=list)
    finalization_eligible: bool = False
    final_document: FinalDocumentMeta | None = None
    created_at: datetime
    updated_at: datetime


SAFE_MESSAGES = {
    "not_an_rfp": "This file is not a request for a HealthCore proposal.",
    "phi_detected": (
        "Protected information was detected. Submit a privacy-safe document so Compliance can handle it."
    ),
    "conversion_failed": "The PDF could not be read. Check the file and try again.",
    "processing_failed": "Intake did not finish. You can retry this ticket.",
    "analyzing": "Intake is still running.",
    "intake_complete": "Intake analysis is ready. This is not a proposal or an approval.",
    "drafting": "Proposal drafts are being written. This is not an approval.",
    "under_evaluation": "Drafts are being checked. This is not an approval.",
    "part2_ready": "Automated pre-review is complete. This is not a human approval.",
    "needs_human_review": "At least one section needs human review. This is not an approval.",
    "response_failed": "Drafting did not finish. You can try generation again.",
    "waiting_for_approval": "Department owners are reviewing the current drafts. This is not a finished proposal.",
    "done": "The proposal document is ready for staff to read. It is not a signed contract.",
}


def part2_ready(status: str, processing_state: str) -> bool:
    return processing_state == "succeeded" and status in {"under_evaluation", "needs_human_review"}


def safe_message(status: str, processing_state: str, reason_code: str | None) -> str:
    if processing_state == "failed" and status in {"drafting", "under_evaluation"}:
        return SAFE_MESSAGES["response_failed"]
    if processing_state == "failed":
        return SAFE_MESSAGES["processing_failed"]
    if status == "under_evaluation" and processing_state == "succeeded":
        return SAFE_MESSAGES["part2_ready"]
    if reason_code in SAFE_MESSAGES:
        return SAFE_MESSAGES[reason_code]
    if status in SAFE_MESSAGES:
        return SAFE_MESSAGES[status]
    return SAFE_MESSAGES["analyzing"]
