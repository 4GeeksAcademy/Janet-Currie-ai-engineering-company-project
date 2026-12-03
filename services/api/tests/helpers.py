"""Shared test helpers: env + TinyDB isolation + register/login."""

from __future__ import annotations

import atexit
import os
import sys
import tempfile
from pathlib import Path

API_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = API_ROOT.parents[1]
SCRIPTS = REPO_ROOT / "scripts"

_fd, AUTH_DB = tempfile.mkstemp(suffix="-auth.json")
os.close(_fd)
_inv_fd, INV_DB = tempfile.mkstemp(suffix="-inventory.sqlite")
os.close(_inv_fd)
os.environ["SECRET_KEY"] = "test-secret-key-for-unittest"
os.environ["AUTH_DB_PATH"] = AUTH_DB
os.environ["DATABASE_URL"] = f"sqlite:///{INV_DB}"
os.environ.setdefault("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
os.environ["REQUEST_TIMING"] = "0"
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/0")
_ckpt_fd, AGENT_CHECKPOINT = tempfile.mkstemp(suffix="-agent-checkpoints.sqlite")
os.close(_ckpt_fd)
_trace_fd, AGENT_TRACE = tempfile.mkstemp(suffix="-agent-traces.sqlite")
os.close(_trace_fd)
os.environ["AGENT_CHECKPOINT_PATH"] = AGENT_CHECKPOINT
os.environ["AGENT_TRACE_PATH"] = AGENT_TRACE
_memory_fd, AGENT_MEMORY = tempfile.mkstemp(suffix="-agent-memory.sqlite")
os.close(_memory_fd)
os.environ["AGENT_MEMORY_PATH"] = AGENT_MEMORY
_chat_fd, AGENT_CHAT = tempfile.mkstemp(suffix="-agent-chat.sqlite")
os.close(_chat_fd)
os.environ["AGENT_CHAT_PATH"] = AGENT_CHAT
os.environ.setdefault("AGENT_RATE_LIMIT", "1000")
_quota_fd, AGENT_QUOTA = tempfile.mkstemp(suffix="-agent-quota.json")
os.close(_quota_fd)
os.environ["AGENT_QUOTA_PATH"] = AGENT_QUOTA
_rfp_fd, RFP_CHECKPOINT = tempfile.mkstemp(suffix="-rfp-checkpoints.sqlite")
os.close(_rfp_fd)
os.environ["RFP_CHECKPOINT_PATH"] = RFP_CHECKPOINT

for path in (str(API_ROOT), str(SCRIPTS), str(REPO_ROOT / "data")):
    if path not in sys.path:
        sys.path.insert(0, path)

from fastapi.testclient import TestClient  # noqa: E402

from app.auth.db import close_db  # noqa: E402
from app.main import app  # noqa: E402

# After app.database load_dotenv: unit tests must not call live PostgREST.
os.environ.pop("SUPABASE_URL", None)
os.environ.pop("SUPABASE_SERVICE_ROLE_KEY", None)
os.environ.pop("SUPABASE_KEY", None)

client = TestClient(app)
client.__enter__()
atexit.register(client.__exit__, None, None, None)


def reset_auth_db() -> None:
    close_db()
    path = Path(os.environ["AUTH_DB_PATH"])
    if path.exists():
        path.unlink()


def reset_inventory_db() -> None:
    from sqlmodel import SQLModel

    from app.database import get_engine, init_db

    SQLModel.metadata.drop_all(get_engine())
    init_db()


def register(
    email: str = "alice@healthcore.example",
    password: str = "secret123",
    **extra,
) -> dict:
    body = {"email": email, "password": password, **extra}
    response = client.post("/users", json=body)
    return response


def login(email: str = "alice@healthcore.example", password: str = "secret123"):
    return client.post(
        "/auth/login",
        data={"username": email, "password": password},
    )


def auth_header(email: str = "alice@healthcore.example", password: str = "secret123") -> dict[str, str]:
    register(email=email, password=password)
    token = login(email=email, password=password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def admin_header(
    email: str = "admin@healthcore.example",
    password: str = "adminpass",
) -> dict[str, str]:
    from app.auth.models import Role
    from app.auth.security import hash_password
    from app.auth.service import create_user

    create_user(
        email=email,
        hashed_password=hash_password(password),
        role=Role.admin,
        name="Local Admin",
    )
    token = login(email=email, password=password).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
