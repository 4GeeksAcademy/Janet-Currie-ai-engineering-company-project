"""Compliance chat socket. The model stream is a fake with cancel instrumentation."""

from __future__ import annotations

import queue
import threading
from types import SimpleNamespace

import pytest
from starlette.websockets import WebSocketDisconnect

from app.agent import graph as agent_graph
from app.agent.chat.store import RECOVERY_REASON, ChatStore
from app.agent.harness import PERSONAL_REDIRECT, SAFE_OUTPUT
from pipelines.rag import GenerationCancelled, GenerationUnavailableError
from tests.helpers import auth_header, client, login, register

ORIGIN = {"origin": "http://localhost:3001"}


class Script:
    def __init__(self) -> None:
        self.started = 0
        self.cancelled = 0
        self.closed = 0
        self.prompts: list[str] = []
        self.mode = "finish"
        self.first = threading.Event()
        self.release = threading.Event()

    def iterate(self, _system, user, control, client_factory=None):
        self.started += 1
        self.prompts.append(user)
        try:
            if self.mode == "unsafe":
                yield "The policy says PATI"
                yield "ENT-MARKER remains withheld."
                return
            if self.mode == "citation":
                yield ("Approved guidance applies to staff reports. " * 8) + "See missing-note.md"
                return
            if self.mode == "fail":
                raise GenerationUnavailableError("secret traceback from the provider")
            if self.mode == "unicode":
                yield "naïve  " + ("policy " * 40)
                return
            if self.mode == "block" and self.started == 1:
                yield "Alpha " * 30
                self.first.set()
                if not control.aborted.wait(3):
                    raise GenerationCancelled("closed")
                self.cancelled += 1
                raise GenerationCancelled("closed")
            if self.mode == "pause":
                yield "Alpha " * 30
                self.first.set()
                self.release.wait(2)
            yield "UK GDPR applies to the approved guidance. " * 6
        finally:
            self.closed += 1
            control.mark_closed()


@pytest.fixture
def script(monkeypatch: pytest.MonkeyPatch) -> Script:
    fake = Script()
    monkeypatch.setattr(agent_graph, "load_settings", lambda **_kwargs: SimpleNamespace(k=5, min_score=0.4))
    monkeypatch.setattr(
        agent_graph,
        "retrieve",
        lambda *_args, **_kwargs: [{"source_document": "policy.md", "text": "Approved guidance."}],
    )
    monkeypatch.setattr("app.agent.chat.stream.iter_model_deltas", fake.iterate)
    return fake


def _token(headers: dict[str, str]) -> str:
    return headers["Authorization"].split(" ", 1)[1]


def _session(headers: dict[str, str]) -> dict:
    response = client.post("/agent/chat/sessions", headers=headers)
    assert response.status_code == 200
    body = response.json()
    assert body["agent_id"] == "compliance_assistant"
    assert body["status"] == "active"
    assert len(body["session_id"]) == 32
    assert body["user_id"]
    assert body["created_at"].endswith("Z")
    return body


def _connect(session_id: str, token: str, origin: str = "http://localhost:3001"):
    return client.websocket_connect(
        f"/agent/chat/ws?session_id={session_id}",
        headers={"origin": origin},
    )


def _auth(ws, token: str) -> dict:
    ws.send_json({"event": "auth", "data": {"token": token}})
    frame = ws.receive_json()
    assert frame["event"] == "session_snapshot"
    return frame


def _until(ws, name: str, limit: int = 12) -> list[dict]:
    frames = []
    for _ in range(limit):
        frame = ws.receive_json()
        frames.append(frame)
        if frame["event"] == name:
            return frames
    raise AssertionError(frames)


def test_session_requires_a_signed_in_owner() -> None:
    assert client.post("/agent/chat/sessions").status_code == 401
    owner = auth_header(email="chat-owner@healthcore.example")
    session = _session(owner)
    other = auth_header(email="chat-other@healthcore.example")
    with _connect(session["session_id"], _token(other)) as ws:
        ws.send_json({"event": "auth", "data": {"token": _token(other)}})
        with pytest.raises(WebSocketDisconnect) as caught:
            ws.receive_json()
    assert caught.value.code == 1008


def test_auth_rejects_bad_origin_token_and_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    headers = auth_header(email="chat-auth@healthcore.example")
    session = _session(headers)
    token = _token(headers)
    with _connect(session["session_id"], token, origin="http://evil.example") as ws:
        with pytest.raises(WebSocketDisconnect) as caught:
            ws.receive_json()
    assert caught.value.code == 1008

    with _connect(session["session_id"], token) as ws:
        ws.send_json({"event": "auth", "data": {"token": "not-a-token"}})
        with pytest.raises(WebSocketDisconnect) as caught:
            ws.receive_json()
    assert caught.value.code == 1008

    monkeypatch.setenv("CHAT_AUTH_SECONDS", "0.2")
    with _connect(session["session_id"], token) as ws:
        with pytest.raises(WebSocketDisconnect) as caught:
            ws.receive_json()
    assert caught.value.code == 1008


def test_reset_token_and_unknown_session_do_not_open(monkeypatch: pytest.MonkeyPatch) -> None:
    from app.auth.security import create_reset_token
    from app.auth.service import create_password_reset, get_user_by_email
    from datetime import datetime, timedelta, timezone

    headers = auth_header(email="chat-reset@healthcore.example")
    session = _session(headers)
    user = get_user_by_email("chat-reset@healthcore.example")
    jti = create_password_reset(user["id"], datetime.now(timezone.utc) + timedelta(minutes=5))
    reset = create_reset_token(user_id=user["id"], jti=jti)
    with _connect(session["session_id"], reset) as ws:
        ws.send_json({"event": "auth", "data": {"token": reset}})
        with pytest.raises(WebSocketDisconnect) as caught:
            ws.receive_json()
    assert caught.value.code == 1008

    with _connect("ab" * 16, _token(headers)) as ws:
        ws.send_json({"event": "auth", "data": {"token": _token(headers)}})
        with pytest.raises(WebSocketDisconnect) as caught:
            ws.receive_json()
    assert caught.value.code == 1008


def test_stream_reaches_the_client_before_the_model_finishes(script: Script) -> None:
    script.mode = "pause"
    headers = auth_header(email="chat-stream@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-stream",
                },
            }
        )
        frames = _until(ws, "token_chunk")
        assert script.first.is_set()
        assert not script.release.is_set()
        token = next(frame for frame in frames if frame["event"] == "token_chunk")
        assert token["data"]["sequence"] == 1
        assert token["data"]["token"]
        assert "tool" not in token["event"]
        script.release.set()
        done = _until(ws, "generation_completed")
        assert done[-1]["data"]["generation_id"] == token["data"]["generation_id"]
        assert script.started == 1


def test_unicode_spacing_and_two_subscribers_share_one_run(script: Script) -> None:
    script.mode = "unicode"
    headers = auth_header(email="chat-fanout@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        room = client.app.state.chat_hub.rooms[session["session_id"]]
        extra: queue.Queue = queue.Queue()
        room.subscribers.append(extra)
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-unicode",
                },
            }
        )
        frames = _until(ws, "generation_completed")
        chunks = [frame["data"]["token"] for frame in frames if frame["event"] == "token_chunk"]
        assert "".join(chunks).startswith("naïve  ")
        assert "  " in "".join(chunks)
        assert script.started == 1
        mirrored = []
        while not extra.empty():
            mirrored.append(extra.get_nowait())
        assert any(item and item["event"] == "token_chunk" for item in mirrored)


def test_interrupt_cancels_the_stream_and_starts_a_new_turn(script: Script) -> None:
    script.mode = "block"
    headers = auth_header(email="chat-stop@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about HIPAA?",
                    "client_event_id": "cmd-hipaa",
                },
            }
        )
        first = _until(ws, "token_chunk")
        generation_id = next(frame["data"]["generation_id"] for frame in first if frame["event"] == "token_chunk")
        ws.send_json(
            {
                "event": "interrupt_requested",
                "data": {
                    "session_id": session["session_id"],
                    "generation_id": generation_id,
                    "new_input": "wait, my question was about UK GDPR, not HIPAA",
                    "client_event_id": "cmd-gdpr",
                },
            }
        )
        stopped = _until(ws, "generation_interrupted")
        assert script.cancelled == 1
        assert script.closed >= 1
        assert stopped[-1]["data"]["status"] == "interrupted"
        assert stopped[-1]["data"]["generation_id"] == generation_id
        later = [frame for frame in stopped if frame["event"] == "token_chunk"]
        assert all(frame["data"]["generation_id"] == generation_id for frame in later)
        finished = _until(ws, "generation_completed")
        assert finished[-1]["data"]["generation_id"] != generation_id
        assert script.started == 2
        assert "UK GDPR" in script.prompts[-1]
        assert "not HIPAA" in script.prompts[-1]
        stored = client.app.state.chat_store.history(session["session_id"])[0]
        interrupted = next(item for item in stored if item["status"] == "interrupted")
        assert interrupted["text"].startswith("Alpha")
        assert all(frame["event"] != "token_chunk" or frame["data"]["generation_id"] != generation_id for frame in finished)


def test_duplicate_and_second_message_do_not_start_another_run(script: Script) -> None:
    script.mode = "pause"
    headers = auth_header(email="chat-dup@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        payload = {
            "event": "user_message",
            "data": {
                "session_id": session["session_id"],
                "text": "What does the approved guidance say about UK GDPR?",
                "client_event_id": "cmd-once",
            },
        }
        ws.send_json(payload)
        _until(ws, "token_chunk")
        ws.send_json(payload)
        duplicate = ws.receive_json()
        assert duplicate["event"] == "error"
        assert duplicate["data"]["code"] == "duplicate_command"
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-again",
                },
            }
        )
        busy = ws.receive_json()
        assert busy["data"]["code"] == "generation_in_progress"
        assert script.started == 1
        script.release.set()
        _until(ws, "generation_completed")


def test_rejected_input_is_not_stored_or_sent_to_the_model(script: Script) -> None:
    headers = auth_header(email="chat-refuse@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "Write a salary email",
                    "client_event_id": "cmd-salary",
                },
            }
        )
        frames = _until(ws, "generation_completed")
        assert script.started == 0
        assert any(PERSONAL_REDIRECT in (frame["data"].get("token") or "") for frame in frames)
        stored = client.app.state.chat_store.history(session["session_id"])[0]
        assert all("salary" not in item["text"].lower() for item in stored)
        ws.send_json({"event": "user_message", "data": {"session_id": session["session_id"], "text": "   ", "client_event_id": "cmd-empty"}})
        empty = ws.receive_json()
        assert empty["data"]["code"] == "empty_input"
        ws.send_json({"event": "nope", "data": {"session_id": session["session_id"], "client_event_id": "cmd-unknown"}})
        unknown = ws.receive_json()
        assert unknown["data"]["code"] == "unknown_event"
        ws.send_bytes(b"\x00\x01")
        binary = ws.receive_json()
        assert binary["data"]["code"] == "binary_rejected"


def test_unsafe_model_text_is_withheld(script: Script) -> None:
    script.mode = "unsafe"
    headers = auth_header(email="chat-unsafe@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-unsafe",
                },
            }
        )
        frames = _until(ws, "generation_completed")
        tokens = "".join(frame["data"].get("token") or "" for frame in frames if frame["event"] == "token_chunk")
        assert "PATIENT" not in tokens
        assert "MARKER" not in tokens
        withheld = next(frame for frame in frames if frame["event"] == "output_withheld")
        assert withheld["data"]["text"] == SAFE_OUTPUT

    script.mode = "citation"
    headers = auth_header(email="chat-cite@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-cite",
                },
            }
        )
        frames = _until(ws, "generation_completed")
        tokens = "".join(frame["data"].get("token") or "" for frame in frames if frame["event"] == "token_chunk")
        assert "missing-note.md" not in tokens


def test_provider_failure_uses_a_safe_terminal_event(script: Script) -> None:
    script.mode = "fail"
    headers = auth_header(email="chat-fail@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-fail",
                },
            }
        )
        frames = _until(ws, "generation_failed")
        assert frames[-1]["data"]["status"] == "failed"
        rendered = str(frames)
        assert "secret" not in rendered
        assert "traceback" not in rendered.lower()
        stored = client.app.state.chat_store.history(session["session_id"])[0]
        failed = next(item for item in stored if item["status"] == "failed")
        assert "secret" not in failed["text"]


def test_reconnect_restores_history_without_a_second_run(script: Script) -> None:
    headers = auth_header(email="chat-restore@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-restore",
                },
            }
        )
        _until(ws, "generation_completed")
    assert script.started == 1
    with _connect(session["session_id"], _token(headers)) as ws:
        snapshot = _auth(ws, _token(headers))
        assert snapshot["data"]["messages"]
        assert any(item["status"] == "completed" for item in snapshot["data"]["messages"])
        assert script.started == 1


def test_restart_repairs_a_streaming_row() -> None:
    headers = auth_header(email="chat-restart@healthcore.example")
    session = _session(headers)
    store = client.app.state.chat_store
    message = store.add_message(
        session_id=session["session_id"],
        role="assistant",
        text="Approved guidance",
        generation_id="gen-abandoned",
        sequence=2,
        status="streaming",
    )
    ChatStore(store.path)
    repaired = store.get_message(message["message_id"])
    assert repaired is not None
    assert repaired["status"] == "interrupted"
    assert repaired["recovery_reason"] == RECOVERY_REASON
    assert repaired["text"] == "Approved guidance"


def test_cancellation_does_not_drop_a_confirmed_memory(script: Script) -> None:
    script.mode = "block"
    created = register(email="chat-memory@healthcore.example", password="secret123")
    user_id = str(created.json()["id"])
    token = login(email="chat-memory@healthcore.example", password="secret123").json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    session = _session(headers)
    memory = client.app.state.agent_memory
    proposal = memory.create_proposal(
        owner_user_id=user_id,
        conversation_id=session["session_id"],
        run_id="already-saved",
        action="add",
        category="operational_correction",
        subject_key="referral-note",
        content="Use the coordinator for referrals.",
        rationale="It may help on a later question.",
    )
    assert proposal["ok"]
    saved = memory.resolve(
        proposal["proposal"].proposal_id,
        owner_user_id=user_id,
        conversation_id=session["session_id"],
        label="approve",
    )
    assert saved["saved"]
    with _connect(session["session_id"], token) as ws:
        _auth(ws, token)
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about HIPAA?",
                    "client_event_id": "cmd-memory",
                },
            }
        )
        first = _until(ws, "token_chunk")
        generation_id = next(frame["data"]["generation_id"] for frame in first if frame["event"] == "token_chunk")
        ws.send_json(
            {
                "event": "interrupt_requested",
                "data": {
                    "session_id": session["session_id"],
                    "generation_id": generation_id,
                    "new_input": "",
                    "client_event_id": "cmd-memory-stop",
                },
            }
        )
        _until(ws, "generation_interrupted")
    active = memory.list_active(user_id)
    assert any(item.content == "Use the coordinator for referrals." for item in active)


def test_stale_interrupt_does_not_cancel_the_replacement(script: Script) -> None:
    script.mode = "block"
    headers = auth_header(email="chat-stale@healthcore.example")
    session = _session(headers)
    with _connect(session["session_id"], _token(headers)) as ws:
        _auth(ws, _token(headers))
        ws.send_json(
            {
                "event": "user_message",
                "data": {
                    "session_id": session["session_id"],
                    "text": "What does the approved guidance say about HIPAA?",
                    "client_event_id": "cmd-stale-1",
                },
            }
        )
        first = _until(ws, "token_chunk")
        old_id = next(frame["data"]["generation_id"] for frame in first if frame["event"] == "token_chunk")
        ws.send_json(
            {
                "event": "interrupt_requested",
                "data": {
                    "session_id": session["session_id"],
                    "generation_id": old_id,
                    "new_input": "wait, my question was about UK GDPR, not HIPAA",
                    "client_event_id": "cmd-stale-2",
                },
            }
        )
        _until(ws, "generation_interrupted")
        started = _until(ws, "generation_started")
        new_id = started[-1]["data"]["generation_id"]
        before = script.cancelled
        ws.send_json(
            {
                "event": "interrupt_requested",
                "data": {
                    "session_id": session["session_id"],
                    "generation_id": old_id,
                    "new_input": "What does the approved guidance say about UK GDPR?",
                    "client_event_id": "cmd-stale-3",
                },
            }
        )
        stale = ws.receive_json()
        assert stale["data"]["code"] == "stale_interrupt"
        assert script.cancelled == before
        assert new_id != old_id
