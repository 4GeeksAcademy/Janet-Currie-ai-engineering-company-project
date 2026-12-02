"""Authenticated RFP ticket routes."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import JSONResponse
from starlette.datastructures import UploadFile

from app.auth.security import get_current_user
from app.rfp.approval_schemas import (
    ApprovalWorkflowAccepted,
    DecisionAccepted,
    DecisionRequest,
    FinalDocumentResponse,
    WorkflowTraceResponse,
)
from app.rfp.approval_service import (
    ApprovalQueueError,
    approval_views,
    current_draft,
    document_payload,
    public_error,
    start_approval,
    submit_decision,
    trace_payload,
)
from app.rfp.repository import (
    TicketConflict,
    TicketNotFound,
    get_ticket,
    list_tickets,
    metadata_for,
    section_counts,
    sections_for,
)
from app.rfp.response import QueuePublishError as ResponseQueueError
from app.rfp.response import start_response
from app.rfp.schemas import (
    DepartmentView,
    MetadataView,
    ReadabilityView,
    TicketAccepted,
    TicketDetail,
    TicketListResponse,
    TicketSummary,
    part2_ready,
    safe_message,
)
from app.rfp.service import QueuePublishError, accept_pdf, reprocess_ticket
from app.rfp.storage import UploadRejected, declared_too_large
from pipelines.rfp_intake.approval_contract import ApprovalError
from pipelines.rfp_intake.schemas import DEPARTMENTS

router = APIRouter(prefix="/rfp", tags=["rfp"])

_UPLOAD_MESSAGES = {
    "bad_extension": "Upload a single PDF.",
    "bad_type": "Upload a single PDF.",
    "too_large": "That PDF is too large.",
    "empty": "The PDF is empty.",
    "bad_signature": "Upload a valid PDF.",
    "unsafe_path": "Upload a single PDF.",
}


@router.post("/tickets", response_model=TicketAccepted, status_code=status.HTTP_202_ACCEPTED)
async def create_rfp_ticket(
    request: Request,
    user: dict = Depends(get_current_user),
) -> TicketAccepted | JSONResponse:
    if declared_too_large(request.headers.get("content-length")):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=_UPLOAD_MESSAGES["too_large"])
    form = await request.form()
    uploads = [item for item in form.values() if isinstance(item, UploadFile)]
    if len(uploads) != 1:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=_UPLOAD_MESSAGES["bad_extension"])
    upload = uploads[0]
    try:
        payload = accept_pdf(
            filename=upload.filename,
            content_type=upload.content_type,
            content_length=None,
            chunks=_chunks(upload),
            created_by_user_id=str(user["id"]),
        )
    except UploadRejected as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=_UPLOAD_MESSAGES.get(exc.reason_code, _UPLOAD_MESSAGES["bad_extension"]),
        ) from None
    except QueuePublishError as exc:
        body = TicketAccepted(
            ticket_id=exc.ticket_id,
            status="analyzing",
            processing_state="failed",
        )
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump())
    return TicketAccepted(**payload)


@router.get("/tickets", response_model=TicketListResponse)
def get_rfp_tickets(
    limit: int = Query(default=20, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    _user: dict = Depends(get_current_user),
) -> TicketListResponse:
    items = []
    for ticket, meta in list_tickets(limit=limit, offset=offset):
        passed, review = section_counts(ticket.ticket_id)
        items.append(
            TicketSummary(
                ticket_id=ticket.ticket_id,
                status=ticket.status,
                processing_state=ticket.processing_state,
                client_name=None if meta is None else meta.client_name,
                client_country=None if meta is None else meta.client_country,
                program_type=None if meta is None else meta.program_type,
                outcome_reason_code=ticket.outcome_reason_code,
                passed_sections=passed,
                review_sections=review,
                created_at=ticket.created_at,
                updated_at=ticket.updated_at,
            )
        )
    return TicketListResponse(items=items, limit=limit, offset=offset)


@router.get("/tickets/{ticket_id}", response_model=TicketDetail)
def get_rfp_ticket(ticket_id: str, user: dict = Depends(get_current_user)) -> TicketDetail:
    ticket = get_ticket(ticket_id)
    if ticket is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    return _detail(ticket, user)


@router.post(
    "/tickets/{ticket_id}/reprocess",
    response_model=TicketAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def reprocess_rfp_ticket(
    ticket_id: str,
    _user: dict = Depends(get_current_user),
) -> TicketAccepted | JSONResponse:
    if get_ticket(ticket_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    try:
        payload = reprocess_ticket(ticket_id)
    except TicketNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found") from None
    except TicketConflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This ticket cannot be reprocessed.",
        ) from None
    except QueuePublishError as exc:
        body = TicketAccepted(
            ticket_id=exc.ticket_id,
            status="analyzing",
            processing_state="failed",
        )
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump())
    return TicketAccepted(**payload)


@router.post(
    "/tickets/{ticket_id}/response-generation",
    response_model=TicketAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_rfp_response(
    ticket_id: str,
    _user: dict = Depends(get_current_user),
) -> TicketAccepted | JSONResponse:
    if get_ticket(ticket_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    try:
        payload = start_response(ticket_id)
    except TicketNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found") from None
    except TicketConflict:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="This ticket cannot start proposal drafts.",
        ) from None
    except ResponseQueueError as exc:
        body = TicketAccepted(
            ticket_id=exc.ticket_id,
            status=exc.status,
            processing_state="failed",
            part2_ready=False,
        )
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump())
    return TicketAccepted(**payload)


@router.post(
    "/tickets/{ticket_id}/approval-workflow",
    response_model=ApprovalWorkflowAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def start_rfp_approval_route(ticket_id: str, _user: dict = Depends(get_current_user)) -> ApprovalWorkflowAccepted | JSONResponse:
    if get_ticket(ticket_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found")
    try:
        payload = start_approval(ticket_id)
    except TicketNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found") from None
    except TicketConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=public_error(exc)) from None
    except ApprovalQueueError as exc:
        body = ApprovalWorkflowAccepted(
            ticket_id=exc.ticket_id,
            status=exc.status,
            processing_state="failed",
        )
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body.model_dump())
    return ApprovalWorkflowAccepted(**payload)


@router.post(
    "/tickets/{ticket_id}/approvals/{department_id}",
    response_model=DecisionAccepted,
    status_code=status.HTTP_202_ACCEPTED,
)
def submit_rfp_decision(
    ticket_id: str,
    department_id: str,
    body: DecisionRequest,
    user: dict = Depends(get_current_user),
) -> DecisionAccepted | JSONResponse:
    try:
        payload = submit_decision(ticket_id, department_id, user, body.model_dump())
    except TicketNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found") from None
    except ApprovalError as exc:
        code = status.HTTP_403_FORBIDDEN if exc.reason_code == "owner" else status.HTTP_400_BAD_REQUEST
        if exc.reason_code in {"conflict", "stale_version", "stale_checkpoint", "stale_approval"}:
            code = status.HTTP_409_CONFLICT
        raise HTTPException(status_code=code, detail=public_error(exc)) from None
    except TicketConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=public_error(exc)) from None
    except ApprovalQueueError as exc:
        body_out = DecisionAccepted(
            ticket_id=exc.ticket_id,
            department_id=department_id,
            status="waiting_for_approval",
            processing_state="failed",
            content_version=body.content_version,
        )
        return JSONResponse(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, content=body_out.model_dump(mode="json"))
    return DecisionAccepted(**payload)


@router.get("/tickets/{ticket_id}/workflow-trace", response_model=WorkflowTraceResponse)
def get_rfp_trace(ticket_id: str, _user: dict = Depends(get_current_user)) -> WorkflowTraceResponse:
    try:
        return WorkflowTraceResponse(**trace_payload(ticket_id))
    except TicketNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found") from None


@router.get("/tickets/{ticket_id}/final-document", response_model=FinalDocumentResponse)
def get_rfp_final_document(ticket_id: str, _user: dict = Depends(get_current_user)) -> FinalDocumentResponse:
    try:
        return FinalDocumentResponse(**document_payload(ticket_id))
    except TicketNotFound:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Ticket not found") from None
    except TicketConflict as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=public_error(exc)) from None


def _chunks(upload: UploadFile):
    while True:
        chunk = upload.file.read(64 * 1024)
        if not chunk:
            break
        yield chunk


_VISIBLE = {"intake_complete", "drafting", "under_evaluation", "needs_human_review", "waiting_for_approval", "done"}


def _detail(ticket, user: dict | None = None) -> TicketDetail:
    visible = ticket.status in _VISIBLE
    meta = metadata_for(ticket.ticket_id) if visible else None
    sections = sections_for(ticket.ticket_id) if visible else []
    metadata = None
    if meta is not None:
        metadata = MetadataView(
            rfp_id=meta.rfp_id,
            client_name=meta.client_name,
            client_country=meta.client_country,
            program_type=meta.program_type,
            covered_population=meta.covered_population,
            deadline=meta.deadline,
            budget_range=meta.budget_range,
            departments_needed=list(meta.departments_needed or []),
            currency=meta.currency,
            classification_confidence=meta.classification_confidence,
            readability=ReadabilityView(
                flesch_reading_ease=meta.flesch_reading_ease,
                flesch_kincaid_grade=meta.flesch_kincaid_grade,
                gunning_fog=meta.gunning_fog,
                word_count=meta.word_count,
                sentence_count=meta.sentence_count,
                character_count=meta.character_count,
                page_count=meta.page_count,
                metric_status=meta.metric_status,
            ),
        )
    departments = []
    for section in sorted(sections, key=lambda row: ("revenue", "clinical", "compliance").index(row.department_id)):
        info = DEPARTMENTS[section.department_id]
        blob = section.evaluation_results or {}
        departments.append(
            DepartmentView(
                department_id=section.department_id,
                department_name=info["name"],
                owner_name=info["owner"],
                key_aspects=list(section.key_aspects or []),
                open_questions=list(section.open_questions or []),
                draft_content=current_draft(ticket.ticket_id, section.department_id, section.draft_content),
                generation_status=blob.get("generation_status"),
                generation_attempts=blob.get("attempts_used"),
                evaluation=blob.get("latest"),
            )
        )
    actor_id = "" if user is None else str(user.get("id") or "")
    approvals, eligible, final_meta = approval_views(ticket.ticket_id, actor_id)
    return TicketDetail(
        ticket_id=ticket.ticket_id,
        status=ticket.status,
        processing_state=ticket.processing_state,
        outcome_reason_code=ticket.outcome_reason_code,
        message=safe_message(ticket.status, ticket.processing_state, ticket.outcome_reason_code),
        part2_ready=part2_ready(ticket.status, ticket.processing_state),
        contains_phi=bool(ticket.contains_phi),
        requires_compliance_review=bool(ticket.requires_compliance_review),
        metadata=metadata,
        departments=departments,
        approvals=approvals,
        finalization_eligible=eligible,
        final_document=final_meta,
        created_at=ticket.created_at,
        updated_at=ticket.updated_at,
    )
