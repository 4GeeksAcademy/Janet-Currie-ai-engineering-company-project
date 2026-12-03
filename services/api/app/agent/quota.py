"""Shared staff budget for Compliance and RFP model calls.

The counters live in one file so the API and the Celery worker see the same
staff id. Redis stays the Celery broker and does not store these keys.
"""

from __future__ import annotations

import json
import os
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

try:
    import fcntl
except ImportError:  # pragma: no cover - this API runs on POSIX
    fcntl = None

DEFAULT_LIMIT = 10
DEFAULT_WINDOW_SECONDS = 60
MAX_LIMIT = 1000
MAX_WINDOW_SECONDS = 3600

BUSY_MESSAGE = "The assistant is busy. Please wait a minute and try again."
UNAVAILABLE_MESSAGE = "The assistant is unavailable. Please try again."

_bound_actor: ContextVar[str] = ContextVar("staff_quota_actor", default="")


class QuotaUnavailable(Exception):
    """The budget store could not be read. The model call must not start."""


class QuotaDecision:
    def __init__(self, allowed: bool, retry_after: int) -> None:
        self.allowed = allowed
        self.retry_after = retry_after


def bind_actor(actor_id: str) -> object:
    return _bound_actor.set(str(actor_id))


def unbind_actor(token: object) -> None:
    _bound_actor.reset(token)


def current_actor() -> str:
    return _bound_actor.get()


@contextmanager
def staff_actor(actor_id: str) -> Iterator[None]:
    token = bind_actor(actor_id)
    try:
        yield
    finally:
        unbind_actor(token)


class StaffQuota:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._clock: Callable[[], float] = time.time
        self._broken = False

    def set_clock(self, clock: Callable[[], float]) -> None:
        self._clock = clock

    def reset(self) -> None:
        with self._lock:
            self._broken = False
            self._replace({})

    def break_store(self) -> None:
        self._broken = True

    def consume(self, actor_id: str) -> QuotaDecision:
        if not str(actor_id).isdigit():
            raise QuotaUnavailable
        try:
            if self._broken or fcntl is None:
                raise RuntimeError("quota store")
            limit, window = _settings()
            with self._lock:
                now = float(self._clock())
                hits = self._update(actor_id, limit, window, now)
                if hits["denied"]:
                    return QuotaDecision(False, hits["retry_after"])
                return QuotaDecision(True, 0)
        except QuotaUnavailable:
            raise
        except Exception as exc:
            raise QuotaUnavailable from exc

    def _update(self, actor_id: str, limit: int, window: int, now: float) -> dict:
        path = _path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            handle.seek(0)
            raw = handle.read()
            loaded: dict = {}
            if raw.strip():
                parsed = json.loads(raw)
                if not isinstance(parsed, dict):
                    raise ValueError("quota store")
                loaded = parsed
            hits = {
                str(key): [float(item) for item in value]
                for key, value in loaded.items()
                if str(key).isdigit() and isinstance(value, list)
            }
            recent = [stamp for stamp in hits.get(actor_id, []) if now - stamp < window]
            denied = len(recent) >= limit
            retry_after = max(1, int(window - (now - min(recent)) + 0.999)) if denied and recent else 1
            if not denied:
                recent.append(now)
            kept = _pruned(hits, actor_id, recent, now, window)
            handle.seek(0)
            handle.truncate()
            handle.write(json.dumps(kept, separators=(",", ":")))
            handle.flush()
            os.fsync(handle.fileno())
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
        return {"recent": recent, "denied": denied, "retry_after": retry_after}

    def _replace(self, hits: dict[str, list[float]]) -> None:
        path = _path()
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("a+", encoding="utf-8") as handle:
            fcntl.flock(handle.fileno(), fcntl.LOCK_EX)
            handle.seek(0)
            handle.truncate()
            handle.write(json.dumps(hits, separators=(",", ":")))
            handle.flush()
            os.fsync(handle.fileno())
            fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def _pruned(
    hits: dict[str, list[float]],
    actor_id: str,
    recent: list[float],
    now: float,
    window: int,
) -> dict[str, list[float]]:
    kept = {
        key: [stamp for stamp in stamps if now - stamp < window]
        for key, stamps in hits.items()
        if key != actor_id
    }
    if recent:
        kept[actor_id] = recent
    return {key: stamps for key, stamps in kept.items() if stamps}


def _path() -> Path:
    override = os.getenv("AGENT_QUOTA_PATH", "").strip()
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[2] / "data" / "agent_quota.json"


def _settings() -> tuple[int, int]:
    limit = int(os.getenv("AGENT_RATE_LIMIT", str(DEFAULT_LIMIT)))
    window = int(os.getenv("AGENT_RATE_WINDOW_SECONDS", str(DEFAULT_WINDOW_SECONDS)))
    if not 1 <= limit <= MAX_LIMIT or not 1 <= window <= MAX_WINDOW_SECONDS:
        raise ValueError("quota settings")
    return limit, window


quota = StaffQuota()
