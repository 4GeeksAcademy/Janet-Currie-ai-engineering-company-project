"""Authenticated Compliance chat session and WebSocket.

The socket does not use the HTTP bearer dependency. The first frame carries the
staff JWT. The token is not placed in the URL.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
import re
import time

from fastapi import APIRouter, Depends, HTTPException, Request, WebSocket, WebSocketDisconnect, status
from pydantic import BaseModel, ConfigDict

from app.agent.graph import NOT_CONFIGURED
from app.auth.security import decode_token, get_current_user
from app.auth.service import get_user_by_id

logger = logging.getLogger("healthcore.agent.chat")

router = APIRouter(prefix="/agent", tags=["agent"])

_SESSION = re.compile(r"^[a-f0-9]{32}$")
FRAME_LIMIT = 16384


class ChatSession(BaseModel):
    model_config = ConfigDict(extra="forbid")

    session_id: str
    agent_id: str
    user_id: str
    status: str
    created_at: str


def auth_seconds() -> float:
    raw = os.getenv("CHAT_AUTH_SECONDS", "5").strip() or "5"
    try:
        value = float(raw)
    except ValueError:
        return 5.0
    return value if value > 0 else 5.0


def recheck_seconds() -> float:
    raw = os.getenv("CHAT_RECHECK_SECONDS", "30").strip() or "30"
    try:
        value = float(raw)
    except ValueError:
        return 30.0
    return value if value > 0 else 30.0


def _user_from_token(token: str) -> tuple[dict, int]:
    payload = decode_token(token)
    sub = payload.get("sub")
    if payload.get("typ") == "reset" or not sub:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
    try:
        user_id = int(sub)
    except (TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        ) from exc
    user = get_user_by_id(user_id)
    if user is None or not user.get("is_active", True):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Could not validate credentials",
        )
    return user, int(payload.get("exp") or 0)


def _origin_ok(websocket: WebSocket) -> bool:
    from app.main import cors_origins

    return websocket.headers.get("origin", "") in set(cors_origins())


@router.post("/chat/sessions", response_model=ChatSession)
def create_chat_session(
    request: Request,
    user: dict = Depends(get_current_user),
) -> ChatSession:
    store = getattr(request.app.state, "chat_store", None)
    memory = getattr(request.app.state, "agent_memory", None)
    if store is None or memory is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=NOT_CONFIGURED,
        )
    session = store.create_session(str(user["id"]))
    if not memory.claim_conversation(str(user["id"]), session["session_id"]):
        store.set_status(session["session_id"], "closed")
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="That conversation could not be found.",
        )
    return ChatSession(**session)


@router.websocket("/chat/ws")
async def chat_socket(websocket: WebSocket, session_id: str = "") -> None:
    await websocket.accept()
    if not _origin_ok(websocket) or not _SESSION.fullmatch(session_id or ""):
        await websocket.close(code=1008)
        return
    try:
        opened = await asyncio.wait_for(websocket.receive(), auth_seconds())
    except TimeoutError:
        await websocket.close(code=1008)
        return
    except WebSocketDisconnect:
        return
    if opened.get("bytes") is not None or opened.get("type") == "websocket.disconnect":
        await websocket.close(code=1008)
        return
    raw = opened.get("text") or ""
    if len(raw) > FRAME_LIMIT:
        await websocket.close(code=1008)
        return
    try:
        frame = json.loads(raw)
    except json.JSONDecodeError:
        await websocket.close(code=1008)
        return
    data = frame.get("data") if isinstance(frame, dict) else None
    token = data.get("token") if isinstance(data, dict) else None
    if not isinstance(frame, dict) or frame.get("event") != "auth" or not isinstance(token, str):
        await websocket.close(code=1008)
        return
    try:
        user, exp = _user_from_token(token)
    except HTTPException:
        await websocket.close(code=1008)
        return
    store = getattr(websocket.app.state, "chat_store", None)
    hub = getattr(websocket.app.state, "chat_hub", None)
    session = store.get_session(session_id) if store is not None else None
    if (
        hub is None
        or session is None
        or session["user_id"] != str(user["id"])
        or session["status"] == "closed"
    ):
        await websocket.close(code=1008)
        return
    room = await hub.room_for(session)
    subscriber = hub.subscribe(room)
    messages, truncated = store.history(session_id)
    await websocket.send_text(
        json.dumps(
            {
                "event": "session_snapshot",
                "data": {
                    "session_id": session_id,
                    "status": session["status"],
                    "messages": messages,
                    "history_truncated": truncated,
                },
            }
        )
    )
    sender = asyncio.create_task(_pump(websocket, subscriber))
    try:
        while True:
            if exp and time.time() >= exp:
                await websocket.close(code=1008)
                return
            try:
                incoming = await asyncio.wait_for(websocket.receive(), recheck_seconds())
            except TimeoutError:
                fresh = get_user_by_id(int(user["id"]))
                if fresh is None or not fresh.get("is_active", True):
                    await websocket.close(code=1008)
                    return
                continue
            except WebSocketDisconnect:
                return
            if incoming.get("type") == "websocket.disconnect":
                return
            if incoming.get("bytes") is not None:
                hub._error(room, "binary_rejected")
                continue
            body = incoming.get("text") or ""
            if len(body) > FRAME_LIMIT:
                hub._error(room, "frame_too_large")
                continue
            try:
                decoded = json.loads(body)
            except json.JSONDecodeError:
                hub._error(room, "malformed")
                continue
            await hub.handle_frame(room, user, token, decoded if isinstance(decoded, dict) else {})
    finally:
        hub.unsubscribe(room, subscriber)
        sender.cancel()
        await hub.cancel_if_idle(room)


async def _pump(websocket: WebSocket, subscriber) -> None:
    try:
        while True:
            event = await asyncio.to_thread(subscriber.get)
            if event is None:
                return
            await websocket.send_text(json.dumps(event))
    except asyncio.CancelledError:
        return
    except Exception:
        logger.info("chat_sender_closed")
