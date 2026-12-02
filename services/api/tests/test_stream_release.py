"""Release holdback and cancellable generation stream. No live model."""

from __future__ import annotations

import threading

import pytest

from app.agent.chat.release import ReleaseBuffer
from app.agent.harness import SAFE_OUTPUT, release_answer
from pipelines.rag import GenerationCancelled, iter_model_deltas


def test_split_marker_is_not_emitted() -> None:
    buffer = ReleaseBuffer([])
    emitted = []
    emitted.extend(buffer.push("The policy says PATI"))
    emitted.extend(buffer.push("ENT-MARKER remains withheld."))
    outcome = buffer.finish()
    assert outcome.allowed is False
    assert outcome.answer == SAFE_OUTPUT
    assert outcome.tail == ()
    joined = "".join(emitted)
    assert "PATIENT" not in joined
    assert "MARKER" not in joined
    assert release_answer(joined or "Approved guidance.").allowed


def test_late_citation_is_not_emitted() -> None:
    buffer = ReleaseBuffer([{"source_document": "policy.md"}])
    prefix = "Approved guidance applies to staff reports. " * 8
    emitted = buffer.push(prefix + "See missing-note.md")
    outcome = buffer.finish()
    joined = "".join(emitted)
    assert "missing-note.md" not in joined
    assert outcome.allowed is False
    assert outcome.answer == SAFE_OUTPUT
    assert "missing-note.md" not in "".join(outcome.tail)


def test_safe_prefix_streams_before_finish() -> None:
    buffer = ReleaseBuffer([{"source_document": "policy.md"}])
    text = "Approved guidance applies to staff reports. " * 8
    emitted = buffer.push(text)
    assert emitted
    assert text.startswith("".join(emitted))
    outcome = buffer.finish()
    assert outcome.allowed
    assert "".join(emitted) + "".join(outcome.tail) == text


def test_model_stream_yields_deltas_and_closes(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "http://models.invalid")
    monkeypatch.setenv("EMBEDDING_MODEL_ID", "embed-test")
    monkeypatch.setenv("GENERATION_MODEL_ID", "gen-test")
    control = _Control()
    clients: list[_Client] = []

    def factory(timeout=None):
        client = _Client(control)
        clients.append(client)
        return client

    chunks = list(iter_model_deltas("system", "user", control, client_factory=factory))
    assert chunks == ["Hi ", "there"]
    assert clients[0].body["stream"] is True
    assert clients[0].closed is True
    assert control.closed is True
    assert clients[0].body["model"] == "gen-test"


def test_model_stream_stops_when_aborted(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_API_KEY", "test-key")
    monkeypatch.setenv("LLM_BASE_URL", "http://models.invalid")
    monkeypatch.setenv("EMBEDDING_MODEL_ID", "embed-test")
    monkeypatch.setenv("GENERATION_MODEL_ID", "gen-test")
    control = _Control()

    def factory(timeout=None):
        return _Client(control, abort_after_first=True)

    with pytest.raises(GenerationCancelled):
        list(iter_model_deltas("system", "user", control, client_factory=factory))
    assert control.closed is True
    assert control.aborted.is_set()


class _Control:
    def __init__(self) -> None:
        self.aborted = threading.Event()
        self.closed = False
        self.client = None

    def attach_client(self, client) -> None:
        self.client = client

    def mark_closed(self) -> None:
        self.closed = True

    def abort(self) -> None:
        self.aborted.set()
        if self.client is not None:
            self.client.close()


class _Client:
    def __init__(self, control: _Control, abort_after_first: bool = False) -> None:
        self.control = control
        self.abort_after_first = abort_after_first
        self.body = None
        self.closed = False

    def stream(self, _method, _url, headers, json):
        self.body = json
        assert headers["Authorization"].startswith("Bearer ")
        return _Response(self)

    def close(self) -> None:
        self.closed = True


class _Response:
    status_code = 200

    def __init__(self, client: _Client) -> None:
        self.client = client

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def iter_lines(self):
        yield 'data: {"choices":[{"delta":{"content":"Hi "}}]}'
        if self.client.abort_after_first:
            self.client.control.abort()
        yield 'data: {"choices":[{"delta":{"content":"there"}}]}'
        yield "data: [DONE]"
