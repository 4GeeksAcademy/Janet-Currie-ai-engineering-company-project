"""SSE framing and the per-connection read loop."""

from __future__ import annotations

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator
from datetime import datetime, timezone

from starlette.requests import Request

from app.auth.service import get_user_by_id
from app.notifications.journal import (
    backfill_arrivals,
    known_ids_above,
    overlap_size,
    record_arrival,
    rows_after,
    rows_for_replay,
)
from app.notifications.models import RfpArrivalEvent

logger = logging.getLogger("healthcore.notifications")


def _seconds(name: str, default: float) -> float:
    raw = os.getenv(name, str(default)).strip()
    try:
        value = float(raw)
    except ValueError:
        return default
    return value if value >= 0 else default


def poll_seconds() -> float:
    return _seconds("NOTIFICATION_POLL_SECONDS", 1.0)


def heartbeat_seconds() -> float:
    return _seconds("NOTIFICATION_HEARTBEAT_SECONDS", 15.0)


def recheck_seconds() -> float:
    return _seconds("NOTIFICATION_RECHECK_SECONDS", 30.0)


def max_loops() -> int:
    raw = os.getenv("NOTIFICATION_MAX_LOOPS", "0").strip()
    try:
        return max(0, int(raw))
    except ValueError:
        return 0


def encode_frame(event_id: int, event: str, data: dict) -> str:
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    return f"id: {event_id}\nevent: {event}\ndata: {payload}\n\n"


def comment(text: str) -> str:
    safe = text.replace("\n", " ").replace("\r", " ")
    return f": {safe}\n\n"


def _user_still_active(user_id: int) -> bool:
    user = get_user_by_id(user_id)
    return user is not None and bool(user.get("is_active", True))


def _row_frame(row: RfpArrivalEvent) -> str | None:
    if row.id is None:
        return None
    payload = dict(row.payload or {})
    return encode_frame(int(row.id), row.event_kind, payload)


async def event_stream(
    request: Request,
    *,
    mode: str,
    cursor: int,
    user_id: int,
    token_exp: datetime,
) -> AsyncIterator[str]:
    """Yield SSE text. The first chunk is a comment so the response can flush."""

    yield comment("connected")
    await asyncio.sleep(0)
    backfill_arrivals()
    baseline = cursor
    seen: set[int] = set()
    if mode == "head":
        floor = max(0, baseline - overlap_size())
        seen = known_ids_above(floor)
        yield encode_frame(baseline, "stream_ready", {"cursor": baseline})
    else:
        yield encode_frame(baseline, "stream_ready", {"cursor": baseline})
        for row in rows_for_replay(baseline):
            if row.id is None or int(row.id) in seen:
                continue
            if int(row.id) <= max(0, baseline - overlap_size()):
                continue
            frame = _row_frame(row)
            if frame is None:
                continue
            seen.add(int(row.id))
            yield frame

    last_beat = asyncio.get_running_loop().time()
    last_check = last_beat
    loops = 0
    limit = max_loops()
    try:
        while True:
            if await request.is_disconnected():
                return
            now = datetime.now(timezone.utc)
            if now >= token_exp:
                logger.info("rfp_stream_closed reason=token_exp user_id=%s", user_id)
                return
            clock = asyncio.get_running_loop().time()
            if clock - last_check >= recheck_seconds():
                last_check = clock
                if not _user_still_active(user_id):
                    logger.info("rfp_stream_closed reason=inactive user_id=%s", user_id)
                    return
            high = max(seen) if seen else baseline
            start = max(0, high - overlap_size())
            for row in rows_after(start):
                if row.id is None:
                    continue
                event_id = int(row.id)
                if event_id in seen:
                    continue
                if event_id <= start:
                    continue
                frame = _row_frame(row)
                if frame is None:
                    continue
                seen.add(event_id)
                yield frame
            clock = asyncio.get_running_loop().time()
            if clock - last_beat >= heartbeat_seconds():
                yield comment("keep-alive")
                last_beat = clock
            loops += 1
            if limit and loops >= limit:
                return
            await asyncio.sleep(poll_seconds())
    finally:
        logger.info("rfp_stream_released user_id=%s", user_id)


def remember_pending(ticket_id: str) -> None:
    """Record an arrival without failing the intake task."""

    try:
        record_arrival(ticket_id)
    except Exception as exc:
        logger.info("rfp_arrival_pending ticket_id=%s error=%s", ticket_id, type(exc).__name__)
