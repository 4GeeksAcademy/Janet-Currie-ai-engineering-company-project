"""Incident analyze / export routes and the persistent manager."""

from __future__ import annotations

import logging
import re
import uuid

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field
from sqlmodel import Session

from app.agent.privacy import is_phi_block, validate_memory_text
from app.database import get_session
from app.incidents.repository import (
    IncidentFieldsInvalid,
    IncidentNotFound,
    TransitionRejected,
    change_status,
    get_incident,
    insert_incident,
    list_incidents,
    public_dict,
    require_fields,
    summary as incident_summary,
)
from incident_rules.manager import BRANCH_VALUES, CATEGORY_VALUES, ORIGINS, STATUSES

from app import store
from src.constants import INVALID_RULE_LABELS, INVALID_RULE_ORDER
from src.export import metrics_csv_text
from src.load import LoadError, load_incidents_from_bytes
from src.summarize import AnalysisSummary, summarize
from src.validate import validate_records

from app.auth.security import get_current_user
from app.incidents.schemas import IncidentAnalysisResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/incidents",
    tags=["incidents"],
    dependencies=[Depends(get_current_user)],
)


def summary_to_json(summary: AnalysisSummary) -> dict:
    invalid_breakdown = []
    for rule in INVALID_RULE_ORDER:
        count = summary.invalid_counts.get(rule, 0)
        if count == 0 and rule == "score_out_of_range":
            continue
        invalid_breakdown.append(
            {
                "rule": rule,
                "label": INVALID_RULE_LABELS[rule],
                "count": count,
            }
        )

    return {
        "source_file": summary.source_file,
        "total_records": summary.total_records,
        "valid_count": summary.valid_count,
        "invalid_count": summary.invalid_count,
        "invalid_breakdown": invalid_breakdown,
        "category_counts": summary.category_counts,
        "status_counts": summary.status_counts,
        "country_counts": summary.country_counts,
        "satisfaction": {
            "scored_cases": summary.scored_cases,
            "closed_valid": summary.closed_valid,
            "average_score": summary.average_score,
            "histogram": {
                str(k): v for k, v in summary.satisfaction_histogram.items()
            },
        },
    }


def _client_load_error_detail(exc: LoadError) -> str:
    text = str(exc).lower()
    if "utf-8" in text:
        return "The file is not valid UTF-8. Please upload a UTF-8 CSV."
    if "missing required columns" in text:
        return "The CSV is missing required columns. Please use a HealthCore incident export."
    if "header" in text:
        return "The CSV has no header row. Please use a HealthCore incident export."
    if "empty" in text:
        return "The uploaded file is empty."
    return "We could not read that CSV. Please check the file and try again."


@router.post("/analyze", response_model=IncidentAnalysisResponse)
async def analyze_incidents(file: UploadFile = File(...)) -> IncidentAnalysisResponse:
    filename = file.filename or "upload.csv"
    if not filename.lower().endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Incorrect file format: expected a .csv file",
        )

    data = await file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")

    try:
        records = load_incidents_from_bytes(data)
    except LoadError as exc:
        logger.info("Incident CSV could not be loaded: %s", type(exc).__name__)
        raise HTTPException(
            status_code=400, detail=_client_load_error_detail(exc)
        ) from exc

    result = validate_records(records)
    summary = summarize(result, source_file=filename)
    store.save_analysis(summary, records)
    return IncidentAnalysisResponse.model_validate(summary_to_json(summary))


@router.get(
    "/results/export",
    response_class=Response,
    response_model=None,
    responses={
        200: {
            "description": "Incident metrics CSV export",
            "content": {"text/csv": {"schema": {"type": "string"}}},
        }
    },
)
def export_results() -> Response:
    latest = store.get_latest()
    if latest is None:
        raise HTTPException(
            status_code=404,
            detail="No analysis results available. Upload a CSV first.",
        )

    csv_body = metrics_csv_text(latest.summary)
    download_name = "incident_metrics_export.csv"
    return Response(
        content=csv_body,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{download_name}"',
        },
    )


_OPAQUE_ID = re.compile(r"^[0-9a-f]{32}$")
PRIVACY_MESSAGE = "Remove identifying patient information."


class IncidentCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    title: str
    description: str
    category: str
    origin: str
    branch: str
    status: str | None = None


class StatusPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    status: str = Field(min_length=1)


def _field_error(errors: list[tuple[str, str]]) -> JSONResponse:
    return JSONResponse(
        status_code=400,
        content={
            "detail": "Please check the highlighted fields.",
            "errors": [{"field": field, "message": message} for field, message in errors],
        },
    )


def _checked_filter(name: str, value: str | None, allowed: tuple[str, ...]) -> str | None:
    if value is None:
        return None
    if value not in allowed:
        raise IncidentFieldsInvalid([(name, _filter_message(name))])
    return value


def _filter_message(name: str) -> str:
    return {
        "status": "Choose a valid status.",
        "origin": "Choose an origin.",
        "branch": "Choose a branch.",
        "category": "Choose a category.",
    }.get(name, "Please check the highlighted fields.")


def _privacy_clean(title: str, description: str) -> bool:
    return not is_phi_block(validate_memory_text(title)) and not is_phi_block(
        validate_memory_text(description)
    )


@router.get("/summary", response_model=None)
def read_summary(session: Session = Depends(get_session)) -> dict:
    return incident_summary(session)


@router.post("", status_code=201, response_model=None)
def create_incident(
    body: IncidentCreate,
    user: dict = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict:
    try:
        require_fields(
            title=body.title,
            description=body.description,
            category=body.category,
            origin=body.origin,
            branch=body.branch,
            status=body.status,
        )
    except IncidentFieldsInvalid as exc:
        return _field_error(exc.errors)
    title = body.title.strip()
    description = body.description.strip()
    if not _privacy_clean(title, description):
        return _field_error([("description", PRIVACY_MESSAGE)])
    row = insert_incident(
        session,
        incident_id=uuid.uuid4().hex,
        title=title,
        description=description,
        category=body.category,
        status="open",
        origin=body.origin,
        branch=body.branch,
        actor_id=str(user["id"]),
    )
    return public_dict(row)


@router.get("", response_model=None)
def read_incidents(
    status: str | None = None,
    origin: str | None = None,
    branch: str | None = None,
    category: str | None = None,
    session: Session = Depends(get_session),
) -> list[dict] | JSONResponse:
    try:
        status = _checked_filter("status", status, STATUSES)
        origin = _checked_filter("origin", origin, ORIGINS)
        branch = _checked_filter("branch", branch, BRANCH_VALUES)
        category = _checked_filter("category", category, CATEGORY_VALUES)
    except IncidentFieldsInvalid as exc:
        return _field_error(exc.errors)
    return [public_dict(row) for row in list_incidents(
        session, status=status, origin=origin, branch=branch, category=category
    )]


@router.get("/{incident_id}", response_model=None)
def read_incident(incident_id: str, session: Session = Depends(get_session)) -> dict | JSONResponse:
    if _OPAQUE_ID.fullmatch(incident_id) is None:
        return _field_error([("id", "That incident id is not valid.")])
    row = get_incident(session, incident_id)
    if row is None:
        raise HTTPException(status_code=404, detail="Incident not found")
    return public_dict(row)


@router.patch("/{incident_id}/status", response_model=None)
def patch_status(
    incident_id: str,
    body: StatusPatch,
    user: dict = Depends(get_current_user),
    session: Session = Depends(get_session),
) -> dict:
    if _OPAQUE_ID.fullmatch(incident_id) is None:
        return _field_error([("id", "That incident id is not valid.")])
    if body.status not in STATUSES:
        return _field_error([("status", "Choose a valid status.")])
    try:
        row = change_status(
            session,
            incident_id=incident_id,
            new_status=body.status,
            actor_id=str(user["id"]),
        )
    except IncidentNotFound:
        raise HTTPException(status_code=404, detail="Incident not found") from None
    except TransitionRejected:
        return _field_error([("status", "That status change is not allowed.")])
    return public_dict(row)
