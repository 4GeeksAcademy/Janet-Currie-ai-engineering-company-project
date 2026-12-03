"""Manager vocabulary, CSV maps, and request checks. Browser reports do not use CSV patient rules."""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

SOURCE_NAMESPACE = "healthcore-incidents-csv"
TITLE_MAX = 120
DESCRIPTION_MAX = 10_000

BRANCHES: tuple[tuple[str, str], ...] = (
    ("central", "Central — Austin Main Clinic"),
    ("austin_north", "Austin — North"),
    ("dallas_uptown", "Dallas Uptown"),
    ("houston_med_center", "Houston Medical Center"),
    ("san_antonio_west", "San Antonio West"),
    ("miami_brickell", "Miami Brickell"),
    ("miami_doral", "Miami Doral"),
    ("orlando_east", "Orlando East"),
    ("tampa_bay", "Tampa Bay"),
    ("atlanta_midtown", "Atlanta Midtown"),
    ("savannah", "Savannah"),
    ("london_city", "London City"),
    ("london_west", "London West End"),
    ("manchester_central", "Manchester Central"),
)
BRANCH_VALUES = tuple(value for value, _label in BRANCHES)
BRANCH_LABELS = dict(BRANCHES)

CATEGORIES: tuple[tuple[str, str], ...] = (
    ("clinical_equipment", "Clinical equipment failure, without patient data"),
    ("it_system", "EHR, portal, billing platform or integration technology failure"),
    ("billing_error", "Billing/claims coding error"),
    ("compliance_breach", "Potential HIPAA/UK GDPR procedural breach; no identifying data"),
    ("patient_experience", "Appointments, communication, waiting; no identifying data"),
    ("staff_issue", "Staff absence/conflict/required-training issue"),
    ("facility_issue", "Water/electricity/HVAC/cleaning"),
    ("referral_issue", "Inter-clinic referral process issue"),
    ("other", "Other incident"),
)
CATEGORY_VALUES = tuple(value for value, _label in CATEGORIES)
CATEGORY_LABELS = dict(CATEGORIES)

STATUSES = ("open", "in_progress", "resolved", "discarded")
STATUS_LABELS = {
    "open": "Open",
    "in_progress": "In progress",
    "resolved": "Resolved",
    "discarded": "Discarded",
}
ORIGINS = ("customer", "branch", "internal")
ORIGIN_LABELS = {
    "customer": "Customer",
    "branch": "Branch",
    "internal": "Internal",
}

TRANSITIONS: dict[str, frozenset[str]] = {
    "open": frozenset({"in_progress", "discarded"}),
    "in_progress": frozenset({"resolved", "discarded"}),
    "resolved": frozenset(),
    "discarded": frozenset(),
}

STATUS_MAP = {
    "OPEN": "open",
    "CLOSED": "resolved",
    "DISCARDED": "discarded",
}
CATEGORY_MAP = {
    "APPOINTMENT": "patient_experience",
    "BILLING": "billing_error",
    "CLINICAL_CARE": "patient_experience",
    "ACCESSIBILITY": "patient_experience",
    "ADMINISTRATIVE": "other",
}
CLINIC_BRANCH = {
    "US-TX-01": "central",
    "US-TX-02": "austin_north",
    "US-TX-03": "houston_med_center",
    "US-FL-01": "miami_brickell",
    "US-FL-02": "orlando_east",
    "US-FL-03": "tampa_bay",
    "US-GA-01": "atlanta_midtown",
    "US-GA-02": "atlanta_midtown",
    "US-GA-03": "savannah",
    "UK-LON-01": "london_city",
    "UK-LON-02": "london_west",
    "UK-MAN-01": "manchester_central",
}


class MapError(ValueError):
    def __init__(self, reason_code: str) -> None:
        self.reason_code = reason_code
        super().__init__(reason_code)


def allowed_next(status: str) -> frozenset[str]:
    return TRANSITIONS.get(status, frozenset())


def transition_allowed(current: str, nxt: str) -> bool:
    return nxt in TRANSITIONS.get(current, frozenset())


def title_from_description(raw_description: str) -> str:
    return raw_description[:TITLE_MAX].strip()


def parse_csv_date(value: str) -> datetime:
    try:
        parsed = datetime.strptime(value, "%Y-%m-%d")
    except ValueError as exc:
        raise MapError("invalid_date") from exc
    return parsed.replace(tzinfo=timezone.utc)


def map_status(csv_status: str) -> str:
    mapped = STATUS_MAP.get(csv_status)
    if mapped is None:
        raise MapError("unknown_status")
    return mapped


def map_category(csv_category: str) -> str:
    mapped = CATEGORY_MAP.get(csv_category)
    if mapped is None:
        raise MapError("unknown_category")
    return mapped


def map_branch(clinic_id: str) -> str:
    """Map a clinic that already passed the analyzer. Unknown clinics fall back to central."""

    return CLINIC_BRANCH.get(clinic_id, "central")


def import_fingerprint(incident_id: str, title: str, created_at: datetime) -> str:
    cleaned = incident_id.strip()
    if cleaned:
        material = f"{SOURCE_NAMESPACE}\n{cleaned}"
    else:
        material = f"{SOURCE_NAMESPACE}\n{title}\n{created_at.isoformat()}"
    return hashlib.sha256(material.encode("utf-8")).hexdigest()


def field_errors(
    *,
    title: str,
    description: str,
    category: str,
    origin: str,
    branch: str,
    status: str | None = None,
) -> list[tuple[str, str]]:
    errors: list[tuple[str, str]] = []
    cleaned_title = title.strip() if isinstance(title, str) else ""
    cleaned_description = description.strip() if isinstance(description, str) else ""
    if not cleaned_title:
        errors.append(("title", "Enter an incident title."))
    elif len(cleaned_title) > TITLE_MAX:
        errors.append(("title", "Use 120 characters or fewer."))
    if not cleaned_description:
        errors.append(("description", "Enter an incident description."))
    elif len(cleaned_description) > DESCRIPTION_MAX:
        errors.append(("description", "Use 10000 characters or fewer."))
    if category not in CATEGORY_VALUES:
        errors.append(("category", "Choose a category."))
    if origin not in ORIGINS:
        errors.append(("origin", "Choose an origin."))
    if branch not in BRANCH_VALUES:
        errors.append(("branch", "Choose a branch."))
    if status is not None and status != "open":
        errors.append(("status", "A new incident starts as open."))
    return errors
