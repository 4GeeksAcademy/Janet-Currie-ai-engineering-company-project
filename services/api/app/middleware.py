"""Optional structured request timing. Never logs bodies, tokens, or emails."""

from __future__ import annotations

import logging
import os
import time

from starlette.types import ASGIApp, Message, Receive, Scope, Send

logger = logging.getLogger("healthcore.timing")

STREAM_PATH = "/notifications/stream"


def request_timing_enabled() -> bool:
    raw = os.getenv("REQUEST_TIMING", "1").strip().lower()
    return raw not in {"0", "false", "off", "no"}


class RequestTimingMiddleware:
    """Pure ASGI timing. The SSE path is not wrapped, because BaseHTTPMiddleware holds the body."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path") or ""
        if path == STREAM_PATH or not request_timing_enabled():
            await self.app(scope, receive, send)
            return
        started = time.perf_counter()
        status = 500

        async def timed_send(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = int(message["status"])
            await send(message)

        try:
            await self.app(scope, receive, timed_send)
        except Exception:
            status = 500
            raise
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            logger.info(
                "request_timing method=%s path=%s status=%s elapsed_ms=%.2f",
                scope.get("method", ""),
                path,
                status,
                elapsed_ms,
            )
