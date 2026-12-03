"""Celery wrappers for RFP approval. Messages carry opaque ids only."""

from __future__ import annotations

import logging
from typing import Any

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
from app.rfp.approval_repository import set_progress
from app.rfp.approval_service import run_finalize, run_resume, run_start
from app.rfp.repository import TicketNotFound
from app.tasks.pipeline_run import PermanentTaskError, retry_countdown
from app.tasks.store import record_exhausted_failure
from pipelines.rfp_intake.approval_contract import ApprovalError, Part3Rejected

logger = logging.getLogger("healthcore.rfp")


def _owner(ticket_id: str) -> str:
    from app.rfp.repository import get_ticket

    ticket = get_ticket(ticket_id)
    if ticket is None:
        return ""
    return str(ticket.created_by_user_id)

TASK_NAME_START = "app.tasks.rfp_approval.start_rfp_approval"
TASK_NAME_RESUME = "app.tasks.rfp_approval.resume_rfp_approval"
TASK_NAME_FINALIZE = "app.tasks.rfp_approval.finalize_rfp_document"


def _retryable(exc: BaseException) -> bool:
    return isinstance(exc, (TimeoutError, ConnectionError, OSError))


def _dlq(task_id: str, task_name: str, attempt_number: int, error: str) -> None:
    record_exhausted_failure(
        task_id=str(task_id),
        task_name=task_name,
        attempt_number=attempt_number,
        error_message=sanitize_error(error),
    )


@celery_app.task(
    bind=True,
    name=TASK_NAME_START,
    acks_late=True,
    max_retries=TASK_MAX_RETRIES,
    soft_time_limit=TASK_SOFT_TIME_LIMIT,
    time_limit=TASK_TIME_LIMIT,
)
def start_rfp_approval(self, ticket_id: str) -> dict[str, Any]:
    try:
        with staff_actor(_owner(ticket_id)):
            return run_start(ticket_id)
    except (Part3Rejected, ApprovalError) as exc:
        set_progress(ticket_id, processing_state="failed")
        logger.info("rfp_approval_start_stopped ticket_id=%s", ticket_id)
        return {"ticket_id": ticket_id, "status": getattr(exc, "reason_code", "stopped")}
    except TicketNotFound:
        return {"ticket_id": ticket_id, "status": "missing"}
    except Exception as exc:
        retries = int(getattr(self.request, "retries", 0) or 0)
        if _retryable(exc) and retries < TASK_MAX_RETRIES:
            set_progress(ticket_id, processing_state="retrying")
            raise self.retry(exc=exc, countdown=retry_countdown(retries)) from exc
        set_progress(ticket_id, processing_state="failed")
        _dlq(str(getattr(self.request, "id", "") or ""), TASK_NAME_START, retries + 1, sanitize_error(exc))
        raise PermanentTaskError("processing_failed") from exc


@celery_app.task(
    bind=True,
    name=TASK_NAME_RESUME,
    acks_late=True,
    max_retries=TASK_MAX_RETRIES,
    soft_time_limit=TASK_SOFT_TIME_LIMIT,
    time_limit=TASK_TIME_LIMIT,
)
def resume_rfp_approval(self, ticket_id: str, department_id: str, approval_event_id: str) -> dict[str, Any]:
    try:
        with staff_actor(_owner(ticket_id)):
            return run_resume(ticket_id, department_id, approval_event_id)
    except (Part3Rejected, ApprovalError) as exc:
        set_progress(ticket_id, processing_state="succeeded")
        logger.info("rfp_approval_resume_stopped ticket_id=%s department_id=%s", ticket_id, department_id)
        return {"ticket_id": ticket_id, "department_id": department_id, "status": getattr(exc, "reason_code", "stopped")}
    except Exception as exc:
        retries = int(getattr(self.request, "retries", 0) or 0)
        if _retryable(exc) and retries < TASK_MAX_RETRIES:
            set_progress(ticket_id, processing_state="retrying")
            raise self.retry(exc=exc, countdown=retry_countdown(retries)) from exc
        set_progress(ticket_id, processing_state="failed")
        _dlq(str(getattr(self.request, "id", "") or ""), TASK_NAME_RESUME, retries + 1, sanitize_error(exc))
        raise PermanentTaskError("processing_failed") from exc


@celery_app.task(
    bind=True,
    name=TASK_NAME_FINALIZE,
    acks_late=True,
    max_retries=TASK_MAX_RETRIES,
    soft_time_limit=TASK_SOFT_TIME_LIMIT,
    time_limit=TASK_TIME_LIMIT,
)
def finalize_rfp_document(self, ticket_id: str) -> dict[str, Any]:
    try:
        with staff_actor(_owner(ticket_id)):
            return run_finalize(ticket_id)
    except (Part3Rejected, ApprovalError):
        logger.info("rfp_approval_finalize_waiting ticket_id=%s", ticket_id)
        return {"ticket_id": ticket_id, "status": "waiting_for_approval"}
    except Exception as exc:
        retries = int(getattr(self.request, "retries", 0) or 0)
        if _retryable(exc) and retries < TASK_MAX_RETRIES:
            raise self.retry(exc=exc, countdown=retry_countdown(retries)) from exc
        _dlq(str(getattr(self.request, "id", "") or ""), TASK_NAME_FINALIZE, retries + 1, sanitize_error(exc))
        raise PermanentTaskError("processing_failed") from exc


def enqueue_start(ticket_id: str) -> str:
    configure_celery(celery_app, url=require_redis_url())
    try:
        result = start_rfp_approval.apply_async(args=[ticket_id])
    except Exception as exc:
        raise BrokerUnavailableError("task broker is unavailable") from exc
    if result.id is None:
        raise BrokerUnavailableError("task broker did not return a task id")
    return str(result.id)


def enqueue_resume(ticket_id: str, department_id: str, approval_event_id: str) -> str:
    configure_celery(celery_app, url=require_redis_url())
    try:
        result = resume_rfp_approval.apply_async(args=[ticket_id, department_id, approval_event_id])
    except Exception as exc:
        raise BrokerUnavailableError("task broker is unavailable") from exc
    if result.id is None:
        raise BrokerUnavailableError("task broker did not return a task id")
    return str(result.id)


def enqueue_finalize(ticket_id: str) -> str:
    configure_celery(celery_app, url=require_redis_url())
    try:
        result = finalize_rfp_document.apply_async(args=[ticket_id])
    except Exception as exc:
        raise BrokerUnavailableError("task broker is unavailable") from exc
    if result.id is None:
        raise BrokerUnavailableError("task broker did not return a task id")
    return str(result.id)
