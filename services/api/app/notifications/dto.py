"""Allowlisted arrival payload. Never a ticket ORM dump."""

from __future__ import annotations

from datetime import datetime, timezone

from app.rfp.models import RfpMetadataRecord, RfpTicket

ALLOWED_FIELDS = (
    "ticket_id",
    "rfp_id",
    "status",
    "created_at",
    "client_name",
    "client_country",
    "program_type",
)
COUNTRIES = frozenset({"US", "UK"})


def isoformat_utc(value: datetime) -> str:
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    else:
        value = value.astimezone(timezone.utc)
    text = value.isoformat()
    if text.endswith("+00:00"):
        return text[:-6] + "Z"
    return text


def arrival_payload(ticket: RfpTicket, metadata: RfpMetadataRecord | None) -> dict[str, str]:
    """Freeze the creation notice. Status is analyzing even after the ticket moves on."""

    if not ticket.rfp_id:
        raise ValueError("rfp_id")
    payload: dict[str, str] = {
        "ticket_id": ticket.ticket_id,
        "rfp_id": ticket.rfp_id,
        "status": "analyzing",
        "created_at": isoformat_utc(ticket.created_at),
    }
    if metadata is not None:
        if metadata.client_name:
            payload["client_name"] = metadata.client_name
        if metadata.client_country in COUNTRIES:
            payload["client_country"] = metadata.client_country
        if metadata.program_type:
            payload["program_type"] = metadata.program_type
    return {key: payload[key] for key in ALLOWED_FIELDS if key in payload}
