"""SQLite transcript for Compliance chat.

Approved memories and graph checkpoints stay in their own files. This store
keeps screened user text and released assistant text only.
"""

from __future__ import annotations

import os
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path

HISTORY_LIMIT = 100
RECOVERY_REASON = "recovered_after_restart"
SESSION_STATUSES = frozenset({"active", "interrupted", "closed"})
MESSAGE_STATUSES = frozenset({"streaming", "completed", "interrupted", "failed"})


def chat_path() -> str:
    default_dir = Path(__file__).resolve().parents[3] / "data"
    data_dir = Path(os.environ.get("AGENT_DATA_DIR", default_dir))
    path = os.environ.get("AGENT_CHAT_PATH", str(data_dir / "agent_chat.sqlite"))
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    return path


def utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


class ChatStore:
    def __init__(self, path: str | None = None) -> None:
        self.path = path or chat_path()
        Path(self.path).parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
        with self._lock, self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS chat_session (
                    session_id TEXT PRIMARY KEY,
                    agent_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS chat_message (
                    message_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    role TEXT NOT NULL,
                    text TEXT NOT NULL,
                    generation_id TEXT,
                    sequence INTEGER NOT NULL,
                    status TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    recovery_reason TEXT NOT NULL DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS chat_command (
                    session_id TEXT NOT NULL,
                    client_event_id TEXT NOT NULL,
                    PRIMARY KEY (session_id, client_event_id)
                );
                """
            )
            conn.execute(
                """
                UPDATE chat_message
                SET status = 'interrupted', recovery_reason = ?
                WHERE status = 'streaming'
                """,
                (RECOVERY_REASON,),
            )

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, check_same_thread=False)
        connection.row_factory = sqlite3.Row
        return connection

    def create_session(self, user_id: str) -> dict:
        session_id = uuid.uuid4().hex
        created_at = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_session (session_id, agent_id, user_id, status, created_at)
                VALUES (?, 'compliance_assistant', ?, 'active', ?)
                """,
                (session_id, user_id, created_at),
            )
        return self.get_session(session_id)  # type: ignore[return-value]

    def get_session(self, session_id: str) -> dict | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM chat_session WHERE session_id = ?",
                (session_id,),
            ).fetchone()
        if row is None:
            return None
        return {
            "session_id": row["session_id"],
            "agent_id": row["agent_id"],
            "user_id": row["user_id"],
            "status": row["status"],
            "created_at": row["created_at"],
        }

    def set_status(self, session_id: str, status: str) -> None:
        if status not in SESSION_STATUSES:
            raise ValueError("status is not valid")
        with self._lock, self._connect() as conn:
            conn.execute(
                "UPDATE chat_session SET status = ? WHERE session_id = ?",
                (status, session_id),
            )

    def add_message(
        self,
        *,
        session_id: str,
        role: str,
        text: str,
        generation_id: str | None,
        sequence: int,
        status: str,
        message_id: str | None = None,
    ) -> dict:
        if status not in MESSAGE_STATUSES:
            raise ValueError("status is not valid")
        message_id = message_id or uuid.uuid4().hex
        created_at = utc_now()
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                INSERT INTO chat_message (
                    message_id, session_id, role, text, generation_id,
                    sequence, status, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (message_id, session_id, role, text, generation_id, sequence, status, created_at),
            )
        return {
            "message_id": message_id,
            "role": role,
            "text": text,
            "generation_id": generation_id,
            "sequence": sequence,
            "status": status,
        }

    def append_released(self, message_id: str, piece: str) -> int:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT text, sequence FROM chat_message WHERE message_id = ?",
                (message_id,),
            ).fetchone()
            if row is None:
                return 0
            sequence = int(row["sequence"]) + 1
            conn.execute(
                """
                UPDATE chat_message
                SET text = ?, sequence = ?, status = 'streaming'
                WHERE message_id = ?
                """,
                (row["text"] + piece, sequence, message_id),
            )
        return sequence

    def update_message(
        self,
        message_id: str,
        *,
        text: str,
        sequence: int,
        status: str,
        recovery_reason: str = "",
    ) -> None:
        if status not in MESSAGE_STATUSES:
            raise ValueError("status is not valid")
        with self._lock, self._connect() as conn:
            conn.execute(
                """
                UPDATE chat_message
                SET text = ?, sequence = ?, status = ?, recovery_reason = ?
                WHERE message_id = ?
                """,
                (text, sequence, status, recovery_reason, message_id),
            )

    def message_text(self, message_id: str) -> str:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT text, sequence, status FROM chat_message WHERE message_id = ?",
                (message_id,),
            ).fetchone()
        if row is None:
            return ""
        return str(row["text"])

    def get_message(self, message_id: str) -> dict | None:
        with self._lock, self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM chat_message WHERE message_id = ?",
                (message_id,),
            ).fetchone()
        if row is None:
            return None
        return _message(row)

    def history(self, session_id: str) -> tuple[list[dict], bool]:
        with self._lock, self._connect() as conn:
            rows = conn.execute(
                """
                SELECT * FROM chat_message
                WHERE session_id = ?
                ORDER BY created_at, rowid
                """,
                (session_id,),
            ).fetchall()
        truncated = len(rows) > HISTORY_LIMIT
        visible = rows[-HISTORY_LIMIT:]
        return [_message(row) for row in visible], truncated

    def remember_command(self, session_id: str, client_event_id: str) -> bool:
        with self._lock, self._connect() as conn:
            cur = conn.execute(
                """
                INSERT INTO chat_command (session_id, client_event_id)
                VALUES (?, ?)
                ON CONFLICT(session_id, client_event_id) DO NOTHING
                """,
                (session_id, client_event_id),
            )
        return cur.rowcount == 1


def _message(row: sqlite3.Row) -> dict:
    payload = {
        "message_id": row["message_id"],
        "role": row["role"],
        "text": row["text"],
        "generation_id": row["generation_id"],
        "sequence": int(row["sequence"]),
        "status": row["status"],
    }
    reason = row["recovery_reason"]
    if reason:
        payload["recovery_reason"] = reason
    return payload
