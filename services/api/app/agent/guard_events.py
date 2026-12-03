"""Sanitized decision records. Staff text never goes in this log."""

from __future__ import annotations

import json
import os
import re
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

GUARDS = ("intake", "scope", "external", "output")
CATEGORIES = ("structural", "content", "security")
ACTIONS = ("block", "redirect", "allow")
_TOKEN = re.compile(r"^[a-z0-9_]{1,64}$")
_ACTOR = re.compile(r"^[0-9]{1,12}$")

_lock = threading.Lock()


def session_id() -> str:
    return os.environ.get("AGENT_GUARD_SESSION", "local")


def log_path() -> Path:
    override = os.environ.get("AGENT_GUARD_LOG")
    if override:
        path = Path(override)
    else:
        path = Path(__file__).resolve().parents[2] / "data" / "agent_guard_events.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def record_event(
    *,
    run_id: str,
    guard: str,
    reason_code: str,
    action: str,
    category: str,
    actor_id: str = "",
    component: str = "",
    result: str = "",
    duration_ms: int | None = None,
) -> bool:
    """Append one decision. False means the row was not written."""

    if (
        guard not in GUARDS
        or category not in CATEGORIES
        or action not in ACTIONS
        or not _TOKEN.fullmatch(reason_code or "")
        or (actor_id and not _ACTOR.fullmatch(actor_id))
        or (component and not _TOKEN.fullmatch(component))
        or (result and not _TOKEN.fullmatch(result))
        or (duration_ms is not None and (not isinstance(duration_ms, int) or duration_ms < 0 or duration_ms > 600_000))
    ):
        guard, category, action = "output", "structural", "block"
        reason_code, actor_id, component, result, duration_ms = "malformed_event", "", "", "", None
    row = {
        "event_id": uuid.uuid4().hex,
        "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "session_id": session_id(),
        "run_id": run_id or "",
        "actor_id": actor_id,
        "component": component,
        "guard": guard,
        "reason_code": reason_code or "unspecified",
        "action": action,
        "result": result,
        "category": category,
    }
    if duration_ms is not None:
        row["duration_ms"] = duration_ms
    try:
        line = json.dumps(row, sort_keys=True)
        with _lock:
            with log_path().open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
    except Exception:
        return False
    return True


def summary(path: Path | None = None, session: str | None = None) -> dict:
    """Count one session. Missing guards and categories are zero."""

    chosen = session if session is not None else session_id()
    by_guard = {guard: {category: 0 for category in CATEGORIES} for guard in GUARDS}
    by_category = {category: 0 for category in CATEGORIES}
    by_reason: dict[str, int] = {}
    total = 0
    source = path or log_path()
    if source.exists():
        for line in source.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue
            if row.get("session_id") != chosen:
                continue
            guard = row.get("guard")
            category = row.get("category")
            if guard not in by_guard or category not in by_category:
                continue
            by_guard[guard][category] += 1
            by_category[category] += 1
            total += 1
            if row.get("action") in {"block", "redirect"}:
                reason = row.get("reason_code")
                if isinstance(reason, str) and _TOKEN.fullmatch(reason):
                    by_reason[reason] = by_reason.get(reason, 0) + 1
    return {
        "session_id": chosen,
        "session_boundary": "AGENT_GUARD_SESSION plus AGENT_GUARD_LOG",
        "total": total,
        "counts_by_category": by_category,
        "counts_by_guard": by_guard,
        "counts_by_reason": by_reason,
        "alert_delivered": False,
    }
