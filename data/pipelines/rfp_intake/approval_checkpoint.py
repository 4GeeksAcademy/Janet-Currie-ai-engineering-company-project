"""RFP checkpoint identity. This saver is separate from the staff-agent checkpoint."""

from __future__ import annotations

from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER


def thread_id(ticket_id: str, department_id: str) -> str:
    if department_id not in DEPARTMENT_ORDER:
        raise ValueError("department")
    if not ticket_id or "/" in ticket_id or ":" in ticket_id:
        raise ValueError("ticket")
    return f"rfp-{ticket_id}:{department_id}"
