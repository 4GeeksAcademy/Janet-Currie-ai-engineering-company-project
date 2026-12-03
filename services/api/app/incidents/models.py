"""Persistent staff incidents. The CSV analyzer does not write these tables."""

from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

_PKG = Path(__file__).resolve().parents[4] / "packages" / "shared" / "incident_rules"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))

from sqlalchemy import CheckConstraint, UniqueConstraint
from sqlmodel import Field, SQLModel

from incident_rules.manager import (
    BRANCH_VALUES,
    CATEGORY_VALUES,
    ORIGINS,
    STATUSES,
)


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _in(column: str, values: tuple[str, ...]) -> str:
    quoted = ", ".join(f"'{value}'" for value in values)
    return f"{column} IN ({quoted})"


class ManagedIncident(SQLModel, table=True):
    __tablename__ = "managed_incident"
    __table_args__ = (
        CheckConstraint("length(trim(title)) >= 1 AND length(title) <= 120", name="ck_managed_incident_title"),
        CheckConstraint("length(trim(description)) >= 1", name="ck_managed_incident_description"),
        CheckConstraint(_in("status", STATUSES), name="ck_managed_incident_status"),
        CheckConstraint(_in("category", CATEGORY_VALUES), name="ck_managed_incident_category"),
        CheckConstraint(_in("origin", ORIGINS), name="ck_managed_incident_origin"),
        CheckConstraint(_in("branch", BRANCH_VALUES), name="ck_managed_incident_branch"),
    )

    id: str = Field(primary_key=True)
    title: str
    description: str
    category: str
    status: str
    origin: str
    branch: str
    created_at: datetime
    updated_at: datetime
    reported_by_user_id: str


class ManagedIncidentImport(SQLModel, table=True):
    __tablename__ = "managed_incident_import"
    __table_args__ = (
        UniqueConstraint("source_namespace", "fingerprint", name="uq_managed_incident_import"),
    )

    id: int | None = Field(default=None, primary_key=True)
    source_namespace: str
    fingerprint: str
    incident_id: str = Field(foreign_key="managed_incident.id")


class ManagedIncidentStatusEvent(SQLModel, table=True):
    __tablename__ = "managed_incident_status_event"

    id: int | None = Field(default=None, primary_key=True)
    incident_id: str = Field(foreign_key="managed_incident.id")
    actor_id: str
    from_status: str
    to_status: str
    changed_at: datetime
