"""Celery wrapper for proposal drafts. The message carries only a ticket id."""

from __future__ import annotations

import logging
from typing import Any

from celery.exceptions import Retry

from app.celery_app import (
    TASK_MAX_RETRIES,
    TASK_SOFT_TIME_LIMIT,
    TASK_TIME_LIMIT,
    BrokerUnavailableError,
    celery_app,
    configure_celery,
    require_redis_url,
)
from app.agent.quota import staff_actor
from app.jobs.job_runner import sanitize_error
from app.rfp.repository import (
    TicketConflict,
    get_ticket,
    is_part2_ready,
    load_response_packet,
    mark_response_failed,
    mark_response_retrying,
    mark_response_running,
    persist_response,
)
from app.tasks.pipeline_run import PermanentTaskError, retry_countdown
from app.tasks.store import record_exhausted_failure
from pipelines.rfp_intake.guidelines import MAX_GENERATION_ATTEMPTS
from pipelines.rfp_intake.handoff import InputRejected, validate_part1
from pipelines.rfp_intake.llm import ModelCallError, live_complete
from pipelines.rfp_intake.response_graph import run_response
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER

logger = logging.getLogger("healthcore.rfp")

TASK_NAME_RFP_RESPONSE = "app.tasks.rfp_response.run_rfp_response"


def _is_retryable(exc: BaseException) -> bool:
    if isinstance(exc, (PermanentTaskError, InputRejected, TicketConflict)):
        return False
    if isinstance(exc, ModelCallError):
        return exc.retryable
    return isinstance(exc, (TimeoutError, ConnectionError, OSError))


def _persist_dlq(task_id: str, attempt_number: int, error: str) -> None:
    record_exhausted_failure(
        task_id=str(task_id),
        task_name=TASK_NAME_RFP_RESPONSE,
        attempt_number=attempt_number,
        error_message=sanitize_error(error),
    )


@celery_app.task(
    bind=True,
    name=TASK_NAME_RFP_RESPONSE,
    acks_late=True,
    max_retries=TASK_MAX_RETRIES,
    soft_time_limit=TASK_SOFT_TIME_LIMIT,
    time_limit=TASK_TIME_LIMIT,
)
def run_rfp_response(self, ticket_id: str) -> dict[str, Any]:
    task_id = str(getattr(self.request, "id", "") or "")
    retries = int(getattr(self.request, "retries", 0) or 0)
    attempt = retries + 1
    ticket = get_ticket(ticket_id)
    if ticket is None:
        raise PermanentTaskError("missing_ticket")
    if is_part2_ready(ticket.status, ticket.processing_state):
        return {"ticket_id": ticket_id, "status": ticket.status}
    mark_response_running(ticket_id)
    try:
        packet = load_response_packet(ticket_id)
        validate_part1(packet)
        pending = [item for item in packet["departments"] if item.get("generation_status") != "passed"]
        generated = []
        if pending:
            with staff_actor(str(ticket.created_by_user_id)):
                generated = run_response(
                    {**packet, "departments": pending},
                    live_complete,
                    max_attempts=MAX_GENERATION_ATTEMPTS,
                )["sections"]
        by_id = {item["department_id"]: item for item in generated}
        ordered = [by_id[department_id] for department_id in DEPARTMENT_ORDER if department_id in by_id]
        outcome = persist_response(ticket_id, ordered, max_attempts=MAX_GENERATION_ATTEMPTS)
        logger.info("rfp_response_complete ticket_id=%s outcome=%s", ticket_id, outcome)
        return {"ticket_id": ticket_id, "status": outcome}
    except Retry:
        raise
    except (InputRejected, TicketConflict, PermanentTaskError) as exc:
        mark_response_failed(ticket_id)
        _persist_dlq(task_id, attempt, sanitize_error(exc))
        raise PermanentTaskError("processing_failed") from exc
    except ModelCallError as exc:
        if exc.retryable and retries < TASK_MAX_RETRIES:
            mark_response_retrying(ticket_id)
            raise self.retry(exc=exc, countdown=max(retry_countdown(retries), int(exc.retry_after or 0))) from exc
        mark_response_failed(ticket_id)
        _persist_dlq(task_id, attempt, exc.reason_code)
        raise PermanentTaskError(exc.reason_code) from exc
    except Exception as exc:
        if _is_retryable(exc) and retries < TASK_MAX_RETRIES:
            mark_response_retrying(ticket_id)
            raise self.retry(exc=exc, countdown=retry_countdown(retries)) from exc
        mark_response_failed(ticket_id)
        _persist_dlq(task_id, attempt, sanitize_error(exc))
        raise


def enqueue_rfp_response(ticket_id: str) -> str:
    url = require_redis_url()
    configure_celery(celery_app, url=url)
    try:
        result = run_rfp_response.apply_async(args=[ticket_id])
    except Exception as exc:
        raise BrokerUnavailableError("task broker is unavailable") from exc
    if result.id is None:
        raise BrokerUnavailableError("task broker did not return a task id")
    logger.info("published task_name=%s task_id=%s", TASK_NAME_RFP_RESPONSE, result.id)
    return str(result.id)
