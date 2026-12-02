"""Start proposal drafting. The request does not call a model."""

from __future__ import annotations

import logging

from app.celery_app import BrokerUnavailableError
from app.rfp.repository import (
    TicketConflict,
    TicketNotFound,
    claim_response,
    is_part2_ready,
    mark_response_failed,
)

logger = logging.getLogger("healthcore.rfp")


class QueuePublishError(RuntimeError):
    def __init__(self, ticket_id: str, status: str) -> None:
        super().__init__("queue_unavailable")
        self.ticket_id = ticket_id
        self.status = status


def start_response(ticket_id: str) -> dict:
    try:
        ticket, should_enqueue = claim_response(ticket_id)
    except TicketNotFound:
        raise
    except TicketConflict:
        raise
    if should_enqueue:
        try:
            from app.tasks.rfp_response import enqueue_rfp_response

            enqueue_rfp_response(ticket_id)
        except BrokerUnavailableError:
            mark_response_failed(ticket_id)
            logger.info("rfp_response_enqueue_failed ticket_id=%s", ticket_id)
            raise QueuePublishError(ticket_id, "drafting") from None
        logger.info("rfp_response_queued ticket_id=%s", ticket_id)
    return {
        "ticket_id": ticket.ticket_id,
        "status": "drafting" if should_enqueue else ticket.status,
        "processing_state": "queued" if should_enqueue else ticket.processing_state,
        "part2_ready": is_part2_ready(ticket.status, ticket.processing_state),
    }
