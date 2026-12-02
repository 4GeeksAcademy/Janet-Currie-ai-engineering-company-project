"""Stream one grounded answer through the existing prompt and release holdback."""

from __future__ import annotations

import threading
from contextvars import ContextVar

from app.agent.chat.release import ReleaseBuffer
from pipelines.rag import (
    EmptyQueryError,
    GenerationCancelled,
    GenerationUnavailableError,
    build_prompt,
    iter_model_deltas,
)
from process.rag import normalize_text

generation_handle: ContextVar[GenerationHandle | None] = ContextVar(
    "generation_handle",
    default=None,
)


class GenerationHandle:
    """Cancel token for one model stream. The chat coordinator owns the callback."""

    def __init__(self, on_delta=None) -> None:
        self.aborted = threading.Event()
        self.emitted: list[str] = []
        self.withheld_text: str | None = None
        self.closed = False
        self._client = None
        self._lock = threading.Lock()
        self._on_delta = on_delta or (lambda _text: None)

    def attach_client(self, client) -> None:
        with self._lock:
            self._client = client
            close_now = self.aborted.is_set()
        if close_now:
            self._close_client()

    def abort(self) -> None:
        self.aborted.set()
        self._close_client()

    def emit(self, text: str) -> None:
        if self.aborted.is_set() or not text:
            return
        self.emitted.append(text)
        self._on_delta(text)

    def withhold(self, safe: str) -> None:
        self.withheld_text = safe

    def mark_closed(self) -> None:
        self.closed = True

    def _close_client(self) -> None:
        with self._lock:
            client = self._client
        if client is None:
            return
        try:
            client.close()
        except Exception:
            return


def stream_grounded_answer(
    question: str,
    passages: list[dict],
    memories: list[str] | None,
    handle: GenerationHandle,
) -> str:
    """Yield released deltas, then return the text the finished gate allows."""

    cleaned = normalize_text(question)
    if not cleaned:
        raise EmptyQueryError("Question is empty.")
    system, user = build_prompt(cleaned, passages, memories or None)
    buffer = ReleaseBuffer(passages)
    try:
        for delta in iter_model_deltas(system, user, handle):
            if handle.aborted.is_set():
                raise GenerationCancelled("The answer stream was closed.")
            if not isinstance(delta, str) or not delta:
                continue
            for piece in buffer.push(delta):
                handle.emit(piece)
        outcome = buffer.finish()
    except GenerationCancelled:
        handle.mark_closed()
        raise
    except GenerationUnavailableError:
        handle.mark_closed()
        raise
    if not outcome.allowed:
        handle.withhold(outcome.answer)
        handle.mark_closed()
        return outcome.answer
    for piece in outcome.tail:
        handle.emit(piece)
    handle.mark_closed()
    return outcome.answer
