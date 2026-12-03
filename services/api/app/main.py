"""FastAPI application for HealthCore Digital."""

from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

import logging

from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exception_handlers import http_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)

# Make scripts/ package importable as `src.*` (Phase 1 shared library)
# `data/` is on the path so `pipelines.pipeline` (ETL) can be imported from routers.
_REPO_ROOT = Path(__file__).resolve().parents[3]
_SCRIPTS = _REPO_ROOT / "scripts"
_DATA = _REPO_ROOT / "data"
for _path in (str(_SCRIPTS), str(_DATA)):
    if _path not in sys.path:
        sys.path.insert(0, _path)

from langgraph.checkpoint.sqlite import SqliteSaver

from app.agent.checkpoint import DurableSafeSaver
from app.agent.chat.hub import ChatHub
from app.agent.chat.store import ChatStore, chat_path
from app.agent.graph import compile_agent
from app.agent.memory_store import MemoryStore, memory_path
from app.agent.trace import SqliteTraceStore, store_paths
from app.database import init_db
from app.cache import report_cache, response_cache
from app.middleware import RequestTimingMiddleware
from app.routers import (  # noqa: E402
    agent,
    auth,
    incidents,
    inventory,
    knowledge,
    agent_chat,
    notifications,
    profiles,
    reporting,
    rfp,
    suppliers,
    tasks,
    telemetry,
    users,
)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    checkpoint_path, trace_path = store_paths()
    _app.state.agent_traces = SqliteTraceStore(trace_path)
    _app.state.agent_memory = MemoryStore(memory_path())
    workers = os.getenv("WEB_CONCURRENCY", "1").strip() or "1"
    if workers != "1":
        logger.warning("chat_single_process_required workers=%s", workers)
    with SqliteSaver.from_conn_string(checkpoint_path) as checkpointer:
        _app.state.agent_graph = compile_agent(DurableSafeSaver(checkpointer))
        _app.state.chat_store = ChatStore(chat_path())
        _app.state.chat_hub = ChatHub(
            _app.state.chat_store,
            _app.state.agent_memory,
            _app.state.agent_graph,
            _app.state.agent_traces,
        )
        try:
            yield
        finally:
            await _app.state.chat_hub.shutdown()
            await asyncio.get_running_loop().shutdown_default_executor()
            response_cache.clear()
            report_cache.clear()


app = FastAPI(
    title="HealthCore API",
    description="Incident analysis, supplier directory, staff authentication, and inventory.",
    version="0.4.0",
    lifespan=lifespan,
)

DEFAULT_CORS_ORIGINS = (
    "http://localhost:3001",
    "http://127.0.0.1:3001",
)


def cors_origins() -> list[str]:
    raw = os.getenv("CORS_ORIGINS", "").strip()
    if not raw:
        return list(DEFAULT_CORS_ORIGINS)
    return [part.strip() for part in raw.split(",") if part.strip()]


app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestTimingMiddleware)

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(profiles.router)
app.include_router(incidents.router)
app.include_router(suppliers.router)
app.include_router(inventory.router)
app.include_router(telemetry.router)
app.include_router(reporting.router)
app.include_router(rfp.router)
app.include_router(tasks.router)
app.include_router(knowledge.router)
app.include_router(agent.router)
app.include_router(agent_chat.router)
app.include_router(notifications.router)


def _manager_incident_path(path: str) -> bool:
    if path.startswith("/api/incidents/analyze") or path.startswith("/api/incidents/results"):
        return False
    return path == "/api/incidents" or path.startswith("/api/incidents/")


_MANAGER_FIELD_MESSAGES = {
    "title": "Enter an incident title.",
    "description": "Enter an incident description.",
    "category": "Choose a category.",
    "origin": "Choose an origin.",
    "branch": "Choose a branch.",
    "status": "Choose a valid status.",
    "body": "Please check the highlighted fields.",
}


@app.exception_handler(RequestValidationError)
async def pydantic_validation_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Surface Pydantic validation errors clearly for the backoffice form."""
    manager = _manager_incident_path(request.url.path)
    errors = []
    for err in exc.errors():
        loc_parts = [str(p) for p in err.get("loc", ()) if p != "body"]
        field = ".".join(loc_parts) or "body"
        if manager:
            message = _MANAGER_FIELD_MESSAGES.get(field, "Please check the highlighted fields.")
        else:
            message = err.get("msg", "Invalid value")
        errors.append({"field": field, "message": message})
    if manager:
        return JSONResponse(
            status_code=400,
            content={"detail": "Please check the highlighted fields.", "errors": errors},
        )
    return JSONResponse(
        status_code=422,
        content={"detail": "Validation failed", "errors": errors},
    )


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    if isinstance(exc, StarletteHTTPException):
        return await http_exception_handler(request, exc)
    if isinstance(exc, RequestValidationError):
        return await pydantic_validation_handler(request, exc)
    logger.exception("Unhandled server error")
    return JSONResponse(
        status_code=500,
        content={"detail": "Something went wrong. Please try again."},
    )


class HealthResponse(BaseModel):
    status: str


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(status="ok")
