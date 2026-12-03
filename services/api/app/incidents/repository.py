"""Read and write manager incidents. The CSV id is never a column here."""

from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import update
from sqlmodel import Session, col, select

from app.incidents.models import (
    ManagedIncident,
    ManagedIncidentImport,
    ManagedIncidentStatusEvent,
    utcnow,
)
from incident_rules.manager import (
    BRANCH_VALUES,
    CATEGORY_VALUES,
    ORIGINS,
    SOURCE_NAMESPACE,
    STATUSES,
    field_errors,
    import_fingerprint,
    transition_allowed,
)


class IncidentFieldsInvalid(Exception):
    def __init__(self, errors: list[tuple[str, str]]) -> None:
        self.errors = errors
        super().__init__("invalid")


class IncidentNotFound(Exception):
    pass


class TransitionRejected(Exception):
    pass


def _aware(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def public_dict(row: ManagedIncident) -> dict:
    return {
        "id": row.id,
        "title": row.title,
        "description": row.description,
        "category": row.category,
        "status": row.status,
        "origin": row.origin,
        "branch": row.branch,
        "created_at": _aware(row.created_at).isoformat(),
        "updated_at": _aware(row.updated_at).isoformat(),
    }


def require_fields(
    *,
    title: str,
    description: str,
    category: str,
    origin: str,
    branch: str,
    status: str | None = None,
) -> None:
    errors = field_errors(
        title=title,
        description=description,
        category=category,
        origin=origin,
        branch=branch,
        status=status,
    )
    if errors:
        raise IncidentFieldsInvalid(errors)


def insert_incident(
    session: Session,
    *,
    incident_id: str,
    title: str,
    description: str,
    category: str,
    status: str,
    origin: str,
    branch: str,
    actor_id: str,
    created_at: datetime | None = None,
    fingerprint: str | None = None,
    commit: bool = True,
) -> ManagedIncident:
    moment = _aware(created_at or utcnow())
    row = ManagedIncident(
        id=incident_id,
        title=title,
        description=description,
        category=category,
        status=status,
        origin=origin,
        branch=branch,
        created_at=moment,
        updated_at=moment,
        reported_by_user_id=actor_id,
    )
    session.add(row)
    if fingerprint is not None:
        session.add(
            ManagedIncidentImport(
                source_namespace=SOURCE_NAMESPACE,
                fingerprint=fingerprint,
                incident_id=incident_id,
            )
        )
    session.flush()
    if commit:
        session.commit()
        session.refresh(row)
    return row


def fingerprint_exists(session: Session, fingerprint: str) -> bool:
    statement = select(ManagedIncidentImport).where(
        ManagedIncidentImport.source_namespace == SOURCE_NAMESPACE,
        ManagedIncidentImport.fingerprint == fingerprint,
    )
    return session.exec(statement).first() is not None


def seed_fingerprint(incident_id: str, title: str, created_at: datetime) -> str:
    return import_fingerprint(incident_id, title, created_at)


def get_incident(session: Session, incident_id: str) -> ManagedIncident | None:
    return session.get(ManagedIncident, incident_id)


def list_incidents(
    session: Session,
    *,
    status: str | None = None,
    origin: str | None = None,
    branch: str | None = None,
    category: str | None = None,
) -> list[ManagedIncident]:
    statement = select(ManagedIncident)
    if status is not None:
        statement = statement.where(ManagedIncident.status == status)
    if origin is not None:
        statement = statement.where(ManagedIncident.origin == origin)
    if branch is not None:
        statement = statement.where(ManagedIncident.branch == branch)
    if category is not None:
        statement = statement.where(ManagedIncident.category == category)
    statement = statement.order_by(col(ManagedIncident.created_at).desc(), col(ManagedIncident.id).desc())
    return list(session.exec(statement).all())


def summary(session: Session) -> dict:
    rows = list(session.exec(select(ManagedIncident.status, ManagedIncident.category, ManagedIncident.origin, ManagedIncident.branch)).all())
    by_status = {value: 0 for value in STATUSES}
    by_category = {value: 0 for value in CATEGORY_VALUES}
    by_origin = {value: 0 for value in ORIGINS}
    by_branch = {value: 0 for value in BRANCH_VALUES}
    for status, category, origin, branch in rows:
        by_status[status] = by_status.get(status, 0) + 1
        by_category[category] = by_category.get(category, 0) + 1
        by_origin[origin] = by_origin.get(origin, 0) + 1
        by_branch[branch] = by_branch.get(branch, 0) + 1
    return {
        "total": len(rows),
        "by_status": by_status,
        "by_category": by_category,
        "by_origin": by_origin,
        "by_branch": by_branch,
    }


def change_status(
    session: Session,
    *,
    incident_id: str,
    new_status: str,
    actor_id: str,
) -> ManagedIncident:
    current = session.get(ManagedIncident, incident_id)
    if current is None:
        raise IncidentNotFound()
    if not transition_allowed(current.status, new_status):
        raise TransitionRejected()
    previous = current.status
    moment = utcnow()
    result = session.execute(
        update(ManagedIncident)
        .where(ManagedIncident.id == incident_id, ManagedIncident.status == previous)
        .values(status=new_status, updated_at=moment)
    )
    if result.rowcount != 1:
        session.rollback()
        raise TransitionRejected()
    session.add(
        ManagedIncidentStatusEvent(
            incident_id=incident_id,
            actor_id=actor_id,
            from_status=previous,
            to_status=new_status,
            changed_at=moment,
        )
    )
    session.commit()
    updated = session.get(ManagedIncident, incident_id)
    if updated is None:
        raise IncidentNotFound()
    return updated
