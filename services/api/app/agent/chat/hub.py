"""One producer per Compliance session, and one queue per attached socket."""

from __future__ import annotations

import asyncio
import logging
import os
import queue
import threading
import time
import uuid

from app.agent.chat.store import ChatStore
from app.agent.chat.stream import GenerationHandle
from app.agent.graph import ANSWER_UNAVAILABLE, NOT_CONFIGURED, SEARCH_UNAVAILABLE, run_agent
from app.agent.guard_events import record_event
from app.agent.harness import screen_question
from app.agent.quota import BUSY_MESSAGE, UNAVAILABLE_MESSAGE, QuotaUnavailable, quota
from pipelines.rag import GenerationCancelled
from process.rag import QUESTION_MAX_CHARS, normalize_text

logger = logging.getLogger("healthcore.agent.chat")

_ERRORS = {
    "empty_input": "Enter a compliance question.",
    "input_too_long": "Question is too long.",
    "session_mismatch": "That chat session could not be used.",
    "unknown_event": "That message could not be used.",
    "malformed": "That message could not be used.",
    "frame_too_large": "That message could not be used.",
    "binary_rejected": "That message could not be used.",
    "generation_in_progress": "A reply is already in progress.",
    "duplicate_command": "That message was already received.",
    "stale_interrupt": "That reply already finished.",
    "nothing_to_interrupt": "There is no reply to stop.",
    "cleanup_failed": "The previous reply could not be stopped.",
    "generation_failed": "The answer service is unavailable. Please try again.",
    "input_rejected": "I cannot use that question. Please ask a de-identified HealthCore compliance question.",
    "rate_limited": BUSY_MESSAGE,
}


def cleanup_seconds() -> float:
    raw = os.getenv("CHAT_CLEANUP_SECONDS", "5").strip() or "5"
    try:
        value = float(raw)
    except ValueError:
        return 5.0
    return value if value > 0 else 5.0


def queue_size() -> int:
    raw = os.getenv("CHAT_QUEUE_SIZE", "32").strip() or "32"
    try:
        value = int(raw)
    except ValueError:
        return 32
    return value if value > 0 else 32


class SessionRoom:
    def __init__(self, session_id: str, owner_user_id: str) -> None:
        self.session_id = session_id
        self.owner_user_id = owner_user_id
        self.subscribers: list[queue.Queue] = []
        self.emit_lock = threading.Lock()
        self.task: asyncio.Task | None = None
        self.handle: GenerationHandle | None = None
        self.generation_id: str | None = None
        self.message_id: str | None = None
        self.run_id: str | None = None
        self.fenced: set[str] = set()
        self.terminal: set[str] = set()
        self.cleanup_failed = False


class ChatHub:
    def __init__(self, store: ChatStore, memory_store, graph, traces) -> None:
        self.store = store
        self.memory = memory_store
        self.graph = graph
        self.traces = traces
        self.rooms: dict[str, SessionRoom] = {}
        self._guard = asyncio.Lock()

    async def room_for(self, session: dict) -> SessionRoom:
        async with self._guard:
            room = self.rooms.get(session["session_id"])
            if room is None:
                room = SessionRoom(session["session_id"], session["user_id"])
                self.rooms[session["session_id"]] = room
            return room

    def subscribe(self, room: SessionRoom) -> queue.Queue:
        subscriber: queue.Queue = queue.Queue(maxsize=queue_size())
        room.subscribers.append(subscriber)
        return subscriber

    def unsubscribe(self, room: SessionRoom, subscriber: queue.Queue) -> None:
        if subscriber in room.subscribers:
            room.subscribers.remove(subscriber)
        self._offer(subscriber, None)

    def publish(self, room: SessionRoom, event: str, data: dict) -> None:
        payload = {"event": event, "data": data}
        for subscriber in list(room.subscribers):
            self._offer(subscriber, payload)

    def _offer(self, subscriber: queue.Queue, payload) -> None:
        try:
            subscriber.put_nowait(payload)
        except queue.Full:
            try:
                subscriber.get_nowait()
            except queue.Empty:
                return
            try:
                subscriber.put_nowait(payload)
            except queue.Full:
                return

    async def cancel_if_idle(self, room: SessionRoom) -> None:
        if room.subscribers:
            return
        if room.task is None or room.task.done():
            return
        await self._stop(room)

    async def shutdown(self) -> None:
        for room in list(self.rooms.values()):
            if room.handle is not None:
                room.handle.abort()
            if room.task is not None and not room.task.done():
                try:
                    await asyncio.wait_for(room.task, cleanup_seconds())
                except TimeoutError:
                    room.task.cancel()

    async def handle_frame(self, room: SessionRoom, user: dict, token: str, frame: dict) -> None:
        event = frame.get("event") if isinstance(frame, dict) else None
        data = frame.get("data") if isinstance(frame, dict) else None
        if not isinstance(event, str) or not isinstance(data, dict):
            self._error(room, "malformed")
            return
        if event not in {"user_message", "interrupt_requested"}:
            self._error(room, "unknown_event")
            return
        command_id = data.get("client_event_id")
        if not isinstance(command_id, str) or not command_id.strip() or len(command_id) > 80:
            self._error(room, "malformed")
            return
        if data.get("session_id") != room.session_id:
            self._error(room, "session_mismatch", client_event_id=command_id)
            return
        if not self.store.remember_command(room.session_id, command_id):
            self._error(room, "duplicate_command", client_event_id=command_id)
            return
        session = self.store.get_session(room.session_id)
        if session is None or session["status"] == "closed" or session["user_id"] != str(user["id"]):
            self._error(room, "session_mismatch", client_event_id=command_id)
            return
        if event == "user_message":
            await self._user_message(room, user, token, data, command_id)
        else:
            await self._interrupt(room, user, token, data, command_id)

    async def _user_message(self, room, user, token, data, command_id: str) -> None:
        if room.cleanup_failed:
            self._error(room, "cleanup_failed", client_event_id=command_id)
            return
        if room.task is not None and not room.task.done():
            self._error(room, "generation_in_progress", client_event_id=command_id)
            return
        text = data.get("text")
        if not isinstance(text, str):
            self._error(room, "malformed", client_event_id=command_id)
            return
        cleaned = self._accept_text(room, user, text, command_id)
        if cleaned is None:
            return
        self._begin(room, user, token, cleaned)

    async def _interrupt(self, room, user, token, data, command_id: str) -> None:
        new_input = data.get("new_input")
        if not isinstance(new_input, str):
            self._error(room, "malformed", client_event_id=command_id)
            return
        target = data.get("generation_id")
        if isinstance(target, str) and target and target != room.generation_id:
            self._error(room, "stale_interrupt", client_event_id=command_id)
            return
        if room.task is None or room.task.done():
            self._error(room, "nothing_to_interrupt", client_event_id=command_id)
            return
        replacement, rejected = self._replacement(room, user, new_input, command_id)
        stopped = await self._stop(room)
        if not stopped:
            return
        if rejected == "long":
            self._error(room, "input_too_long", client_event_id=command_id)
            return
        if isinstance(rejected, str):
            self._error(room, "input_rejected", client_event_id=command_id, message=rejected)
            return
        if isinstance(replacement, str):
            self._begin(room, user, token, replacement)

    def _replacement(self, room, user, new_input: str, command_id: str):
        if not new_input.strip():
            return None, None
        if len(new_input) > QUESTION_MAX_CHARS:
            return None, "long"
        cleaned = normalize_text(new_input)
        if not cleaned:
            return None, None
        decision = self._decision(room, user, cleaned)
        if decision.action != "allow":
            self._remember_refusal(room, user, decision)
            return None, decision.answer or _ERRORS["input_rejected"]
        return cleaned, None

    async def _stop(self, room: SessionRoom) -> bool:
        """Stop the active generation. False means the turn already completed."""

        generation_id = room.generation_id
        message_id = room.message_id
        if not generation_id or not message_id:
            return False
        with room.emit_lock:
            room.fenced.add(generation_id)
        if room.handle is not None:
            room.handle.abort()
        task = room.task
        if task is None:
            return False
        try:
            await asyncio.wait_for(asyncio.shield(task), cleanup_seconds())
        except TimeoutError:
            room.cleanup_failed = True
            self._error(room, "cleanup_failed")
            return False
        message = self.store.get_message(message_id)
        if message and message["status"] == "completed":
            self._error(room, "stale_interrupt")
            return False
        if message is None or message["status"] != "interrupted":
            self._mark_interrupted(room, generation_id, message_id, run_id=room.run_id, owner=room.owner_user_id)
        return True

    def _begin(self, room: SessionRoom, user: dict, token: str, question: str) -> None:
        if room.cleanup_failed:
            self._error(room, "cleanup_failed")
            return
        if room.task is not None and not room.task.done():
            self._error(room, "generation_in_progress")
            return
        actor_id = str(user["id"])
        try:
            decision = quota.consume(actor_id)
        except QuotaUnavailable:
            self._error(room, "rate_limited", message=UNAVAILABLE_MESSAGE)
            return
        if not decision.allowed:
            record_event(
                run_id=room.run_id or "",
                guard="intake",
                reason_code="rate_limited",
                action="block",
                category="structural",
                actor_id=actor_id if actor_id.isdigit() else "",
                component="compliance_chat",
                result="denied",
            )
            self._error(room, "rate_limited")
            return
        user_message_id = uuid.uuid4().hex
        message_id = uuid.uuid4().hex
        generation_id = uuid.uuid4().hex
        run_id = uuid.uuid4().hex
        self.store.add_message(
            session_id=room.session_id,
            role="user",
            text=question,
            generation_id=None,
            sequence=0,
            status="completed",
            message_id=user_message_id,
        )
        self.store.add_message(
            session_id=room.session_id,
            role="assistant",
            text="",
            generation_id=generation_id,
            sequence=0,
            status="streaming",
            message_id=message_id,
        )
        self.store.set_status(room.session_id, "active")
        room.generation_id = generation_id
        room.message_id = message_id
        room.run_id = run_id
        room.handle = GenerationHandle(on_delta=lambda text: self._on_delta(room, generation_id, message_id, text))
        self.publish(
            room,
            "generation_started",
            {
                "session_id": room.session_id,
                "message_id": message_id,
                "generation_id": generation_id,
                "user_message_id": user_message_id,
                "input_retained": True,
            },
        )
        room.task = asyncio.create_task(
            self._produce(room, user, token, question, message_id, generation_id, run_id)
        )

    async def _produce(self, room, user, token, question, message_id, generation_id, run_id) -> None:
        started = time.perf_counter()
        handle = room.handle
        try:
            result = await asyncio.to_thread(
                run_agent,
                self.graph,
                question,
                run_id=run_id,
                trace_store=self.traces,
                staff_token=token,
                owner_user_id=str(user["id"]),
                conversation_id=room.session_id,
                memory_store=self.memory,
                stream_handle=handle,
            )
        except GenerationCancelled:
            self._mark_interrupted(room, generation_id, message_id, run_id=run_id, owner=str(user["id"]))
            return
        except Exception:
            logger.info(
                "chat_turn session_id=%s generation_id=%s status=failed",
                room.session_id,
                generation_id,
            )
            self._mark_failed(room, generation_id, message_id)
            return
        duration_ms = round((time.perf_counter() - started) * 1000)
        logger.info(
            "chat_turn session_id=%s generation_id=%s status=%s duration_ms=%s",
            room.session_id,
            generation_id,
            result.get("status") or "",
            duration_ms,
        )
        if result.get("status") == "failed":
            self._mark_failed(room, generation_id, message_id, text=result.get("answer") or "")
            return
        status_name = result.get("status") or ""
        if status_name in {"grounded", "no_context", "decision_only"}:
            record_event(
                run_id=run_id,
                guard="intake",
                reason_code="approved_source_used" if status_name == "grounded" else status_name,
                action="allow",
                category="content",
                actor_id=str(user["id"]) if str(user["id"]).isdigit() else "",
                component="compliance_chat",
                result=status_name,
                duration_ms=duration_ms,
            )
        self._complete(room, result, message_id, generation_id, handle)

    def _on_delta(self, room: SessionRoom, generation_id: str, message_id: str, text: str) -> None:
        with room.emit_lock:
            if generation_id in room.fenced or generation_id in room.terminal:
                return
            sequence = self.store.append_released(message_id, text)
            self.publish(
                room,
                "token_chunk",
                {
                    "session_id": room.session_id,
                    "message_id": message_id,
                    "generation_id": generation_id,
                    "token": text,
                    "sequence": sequence,
                },
            )

    def _complete(self, room, result: dict, message_id: str, generation_id: str, handle) -> None:
        final = result.get("answer") or ""
        withheld = handle.withheld_text if handle is not None else None
        if withheld is not None:
            final = withheld
        proposal = result.get("memory_proposal") if isinstance(result.get("memory_proposal"), dict) else None
        void_run = None
        with room.emit_lock:
            if generation_id in room.fenced or generation_id in room.terminal:
                self._mark_interrupted_locked(room, generation_id, message_id)
                void_run = room.run_id
            else:
                current = self.store.message_text(message_id)
                if withheld is not None:
                    self.store.update_message(
                        message_id,
                        text=final,
                        sequence=self._sequence(message_id),
                        status="completed",
                    )
                    self.publish(
                        room,
                        "output_withheld",
                        {
                            "session_id": room.session_id,
                            "message_id": message_id,
                            "generation_id": generation_id,
                            "text": final,
                        },
                    )
                elif final.startswith(current):
                    rest = final[len(current) :]
                    if rest:
                        sequence = self.store.append_released(message_id, rest)
                        self.publish(
                            room,
                            "token_chunk",
                            {
                                "session_id": room.session_id,
                                "message_id": message_id,
                                "generation_id": generation_id,
                                "token": rest,
                                "sequence": sequence,
                            },
                        )
                    self.store.update_message(
                        message_id,
                        text=final,
                        sequence=self._sequence(message_id),
                        status="completed",
                    )
                else:
                    self.store.update_message(
                        message_id,
                        text=final,
                        sequence=self._sequence(message_id),
                        status="completed",
                    )
                room.terminal.add(generation_id)
                self.publish(
                    room,
                    "generation_completed",
                    {
                        "session_id": room.session_id,
                        "message_id": message_id,
                        "generation_id": generation_id,
                        "memory_proposal": proposal,
                    },
                )
        if void_run and self.memory is not None:
            try:
                self.memory.void_run(room.owner_user_id, room.session_id, void_run)
            except Exception:
                logger.info("chat_void_failed")

    def _mark_interrupted(self, room, generation_id: str, message_id: str, run_id: str | None = None, owner: str | None = None) -> None:
        with room.emit_lock:
            self._mark_interrupted_locked(room, generation_id, message_id)
        if run_id and owner and self.memory is not None:
            try:
                self.memory.void_run(owner, room.session_id, run_id)
            except Exception:
                logger.info("chat_void_failed")

    def _mark_interrupted_locked(self, room, generation_id: str, message_id: str) -> None:
        if generation_id in room.terminal:
            return
        room.fenced.add(generation_id)
        room.terminal.add(generation_id)
        text = self.store.message_text(message_id)
        sequence = self._sequence(message_id)
        self.store.update_message(message_id, text=text, sequence=sequence, status="interrupted")
        self.store.set_status(room.session_id, "interrupted")
        self.publish(
            room,
            "generation_interrupted",
            {
                "session_id": room.session_id,
                "message_id": message_id,
                "generation_id": generation_id,
                "status": "interrupted",
            },
        )

    def _mark_failed(self, room, generation_id: str, message_id: str, text: str = "") -> None:
        with room.emit_lock:
            if generation_id in room.terminal:
                return
            room.terminal.add(generation_id)
            room.fenced.add(generation_id)
            current = self.store.message_text(message_id)
            allowed = {ANSWER_UNAVAILABLE, NOT_CONFIGURED, SEARCH_UNAVAILABLE}
            safe = current or (text if text in allowed else ANSWER_UNAVAILABLE)
            self.store.update_message(
                message_id,
                text=safe,
                sequence=self._sequence(message_id),
                status="failed",
            )
            self.publish(
                room,
                "generation_failed",
                {
                    "session_id": room.session_id,
                    "message_id": message_id,
                    "generation_id": generation_id,
                    "status": "failed",
                },
            )
        self._error(room, "generation_failed")

    def _accept_text(self, room, user, text: str, command_id: str) -> str | None:
        if len(text) > QUESTION_MAX_CHARS:
            self._error(room, "input_too_long", client_event_id=command_id)
            return None
        cleaned = normalize_text(text)
        if not cleaned:
            self._error(room, "empty_input", client_event_id=command_id)
            return None
        decision = self._decision(room, user, cleaned)
        if decision.action != "allow":
            self._remember_refusal(room, user, decision)
            self._fixed_reply(room, decision.answer or _ERRORS["input_rejected"])
            return None
        return cleaned

    def _decision(self, room, user, cleaned: str):
        breach = False
        confirmation = False
        owner = str(user["id"])
        if self.memory is not None:
            try:
                breach = bool(self.memory.has_topic(owner, room.session_id, "active_breach"))
                confirmation = bool(self.memory.has_pending(owner, room.session_id))
            except Exception:
                logger.info("chat_screen_context_failed")
        return screen_question(cleaned, breach_context=breach, confirmation_open=confirmation)

    def _remember_refusal(self, room, user, decision) -> None:
        if decision.reason_code in {"active_breach", "breach_followup"} and self.memory is not None:
            try:
                self.memory.mark_topic(str(user["id"]), room.session_id, "active_breach")
            except Exception:
                logger.info("chat_screen_mark_failed")
        if decision.guard:
            record_event(
                run_id=uuid.uuid4().hex,
                guard=decision.guard,
                reason_code=decision.reason_code,
                action=decision.action,
                category=decision.category,
            )

    def _fixed_reply(self, room: SessionRoom, answer: str) -> None:
        message_id = uuid.uuid4().hex
        generation_id = uuid.uuid4().hex
        self.store.add_message(
            session_id=room.session_id,
            role="assistant",
            text=answer,
            generation_id=generation_id,
            sequence=1,
            status="completed",
            message_id=message_id,
        )
        self.publish(
            room,
            "generation_started",
            {
                "session_id": room.session_id,
                "message_id": message_id,
                "generation_id": generation_id,
                "input_retained": False,
            },
        )
        self.publish(
            room,
            "token_chunk",
            {
                "session_id": room.session_id,
                "message_id": message_id,
                "generation_id": generation_id,
                "token": answer,
                "sequence": 1,
            },
        )
        with room.emit_lock:
            room.terminal.add(generation_id)
        self.publish(
            room,
            "generation_completed",
            {
                "session_id": room.session_id,
                "message_id": message_id,
                "generation_id": generation_id,
                "memory_proposal": None,
            },
        )

    def _sequence(self, message_id: str) -> int:
        message = self.store.get_message(message_id)
        if message is None:
            return 0
        return int(message["sequence"])

    def _error(self, room: SessionRoom, code: str, client_event_id: str | None = None, message: str | None = None) -> None:
        data = {
            "code": code,
            "message": message or _ERRORS.get(code) or _ERRORS["malformed"],
            "session_id": room.session_id,
        }
        if client_event_id:
            data["client_event_id"] = client_event_id
        self.publish(room, "error", data)
