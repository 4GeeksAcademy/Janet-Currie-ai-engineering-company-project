"""Durable arrival journal. One row per accepted ticket."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import JSON, Column, UniqueConstraint
from sqlmodel import Field, SQLModel

from app.rfp.models import utcnow

EVENT_KIND = "rfp_ticket_created"


class RfpArrivalEvent(SQLModel, table=True):
    __tablename__ = "rfp_arrival_event"
    __table_args__ = (UniqueConstraint("event_kind", "ticket_id"),)

    id: int | None = Field(default=None, primary_key=True)
    ticket_id: str = Field(foreign_key="rfp_ticket.ticket_id", max_length=64, index=True)
    event_kind: str = Field(default=EVENT_KIND, max_length=64)
    payload: dict = Field(sa_column=Column(JSON))
    created_at: datetime = Field(default_factory=utcnow)
