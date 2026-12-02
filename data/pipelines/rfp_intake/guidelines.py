"""Application-owned Part 2 rules. Models cannot add or rename them."""

from __future__ import annotations

MAX_GENERATION_ATTEMPTS = 3
FLESCH_FLOOR = 40
WITHHELD_DRAFT = "This section was withheld because protected information was detected."

RULES = (
    "HC-PHI-001",
    "HC-US-BAA-001",
    "HC-UK-DPA-001",
    "HC-CURRENCY-001",
    "HC-NO-FABRICATION-001",
    "HC-COMPLIANCE-REQUIRED-001",
    "HC-NO-APPROVAL-CLAIM-001",
)


def attempt_limit(value: int | None = None) -> int:
    chosen = MAX_GENERATION_ATTEMPTS if value is None else value
    return max(1, min(5, int(chosen)))


def aspect_refs(department_id: str, aspects: list[str]) -> list[dict[str, str]]:
    return [
        {"id": f"{department_id}-{index}", "text": text}
        for index, text in enumerate(aspects, start=1)
    ]
