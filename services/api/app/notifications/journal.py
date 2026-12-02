"""Commit-order arrival journal shared by the API and the worker."""

from __future__ import annotations

import logging
import os

from sqlalchemy.exc import IntegrityError
from sqlmodel import Session, col, select

from app.database import get_engine
from app.notifications.dto import arrival_payload
from app.notifications.models import EVENT_KIND, RfpArrivalEvent
from app.rfp.models import RfpMetadataRecord, RfpTicket

logger = logging.getLogger("healthcore.notifications")

OVERLAP_DEFAULT = 32
BATCH_DEFAULT = 50


class CursorError(Exception):
    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def overlap_size() -> int:
    raw = os.getenv("NOTIFICATION_CURSOR_OVERLAP", str(OVERLAP_DEFAULT)).strip()
    try:
        value = int(raw)
    except ValueError:
        return OVERLAP_DEFAULT
    return value if value >= 0 else OVERLAP_DEFAULT


def batch_size() -> int:
    raw = os.getenv("NOTIFICATION_BATCH_SIZE", str(BATCH_DEFAULT)).strip()
    try:
        value = int(raw)
    except ValueError:
        return BATCH_DEFAULT
    return value if value > 0 else BATCH_DEFAULT


def _session() -> Session:
    return Session(get_engine())


def parse_cursor(raw: str | None) -> int | None:
    """None means the header is absent and the stream starts at the current head."""

    if raw is None or raw == "":
        return None
    if len(raw) > 20 or not raw.isdigit():
        raise CursorError("invalid")
    return int(raw)


def latest_cursor() -> int:
    with _session() as session:
        row = session.exec(select(RfpArrivalEvent).order_by(col(RfpArrivalEvent.id).desc())).first()
        if row is None or row.id is None:
            return 0
        return int(row.id)


def resolve_cursor(raw: str | None) -> tuple[str, int]:
    """Return ('head', max_id) or ('replay', cursor)."""

    requested = parse_cursor(raw)
    current = latest_cursor()
    if requested is None:
        return "head", current
    if requested > current:
        raise CursorError("expired")
    return "replay", requested


def record_arrival(ticket_id: str) -> bool:
    """Insert one arrival after acceptance. Return True when a new row is stored."""

    with _session() as session:
        ticket = session.get(RfpTicket, ticket_id)
        if ticket is None or not ticket.rfp_id:
            return False
        existing = session.exec(
            select(RfpArrivalEvent).where(
                RfpArrivalEvent.event_kind == EVENT_KIND,
                RfpArrivalEvent.ticket_id == ticket_id,
            )
        ).first()
        if existing is not None:
            return False
        metadata = session.exec(
            select(RfpMetadataRecord).where(RfpMetadataRecord.ticket_id == ticket_id)
        ).first()
        payload = arrival_payload(ticket, metadata)
        session.add(RfpArrivalEvent(ticket_id=ticket_id, event_kind=EVENT_KIND, payload=payload))
        try:
            session.commit()
        except IntegrityError:
            session.rollback()
            return False
    logger.info("rfp_arrival_recorded ticket_id=%s", ticket_id)
    return True


def backfill_arrivals() -> int:
    """Write a missing arrival for every ticket that already has an rfp_id."""

    with _session() as session:
        rows = session.exec(select(RfpTicket.ticket_id).where(col(RfpTicket.rfp_id).is_not(None))).all()
        ticket_ids = list(rows)
    recorded = 0
    for ticket_id in ticket_ids:
        if record_arrival(str(ticket_id)):
            recorded += 1
    return recorded


def _load(session: Session, rows: list[RfpArrivalEvent]) -> list[RfpArrivalEvent]:
    loaded = []
    for row in rows:
        session.expunge(row)
        loaded.append(row)
    return loaded


def rows_for_replay(cursor: int, *, overlap: int | None = None, limit: int | None = None) -> list[RfpArrivalEvent]:
    floor = max(0, cursor - (overlap_size() if overlap is None else overlap))
    amount = batch_size() if limit is None else limit
    with _session() as session:
        rows = session.exec(
            select(RfpArrivalEvent)
            .where(col(RfpArrivalEvent.id) > floor)
            .order_by(col(RfpArrivalEvent.id))
            .limit(amount)
        ).all()
        return _load(session, list(rows))


def rows_after(cursor: int, *, limit: int | None = None) -> list[RfpArrivalEvent]:
    amount = batch_size() if limit is None else limit
    with _session() as session:
        rows = session.exec(
            select(RfpArrivalEvent)
            .where(col(RfpArrivalEvent.id) > cursor)
            .order_by(col(RfpArrivalEvent.id))
            .limit(amount)
        ).all()
        return _load(session, list(rows))


def known_ids_above(floor: int) -> set[int]:
    with _session() as session:
        rows = session.exec(select(RfpArrivalEvent.id).where(col(RfpArrivalEvent.id) > floor)).all()
        return {int(row) for row in rows if row is not None}
