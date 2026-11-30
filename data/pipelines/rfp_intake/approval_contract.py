"""Part 3 decision rules. Authorization uses the immutable user id."""

from __future__ import annotations

import hashlib
import re

from pipelines.rfp_intake.privacy import inspect_text
from pipelines.rfp_intake.schemas import DEPARTMENT_ORDER, DEPARTMENTS

MAX_HUMAN_ROUNDS = 2
MAX_ARBITRATION_ROUNDS = 2
MAX_COMMENT = 500

REASON_CODES = frozenset(
    {
        "commercial_terms",
        "currency_or_pricing",
        "clinical_scope",
        "capacity_needs_revision",
        "privacy_or_agreement",
        "other_safe_change",
        "reject_current_version",
    }
)
RESOLUTION_ACTIONS = frozenset({"reduce_proposed_population", "add_capacity_assumption"})
DECISIONS = frozenset({"approve", "reject", "request_changes"})
HARD_RULES = frozenset(
    {
        "HC-PHI-001",
        "HC-CURRENCY-001",
        "HC-US-BAA-001",
        "HC-UK-DPA-001",
        "HC-NO-FABRICATION-001",
        "HC-NO-APPROVAL-CLAIM-001",
    }
)
ENTRY_STATUSES = frozenset({"under_evaluation", "needs_human_review"})


class Part3Rejected(ValueError):
    def __init__(self, reason_code: str) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code


class ApprovalError(ValueError):
    def __init__(self, reason_code: str) -> None:
        super().__init__(reason_code)
        self.reason_code = reason_code


def content_hash(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def hard_blockers(evaluation: dict | None) -> list[str]:
    body = evaluation or {}
    blockers: list[str] = []
    compliance = body.get("compliance") or {}
    if compliance.get("contains_phi") or body.get("contains_phi"):
        blockers.append("contains_phi")
    for violation in compliance.get("violations") or []:
        rule_id = violation.get("rule_id")
        if rule_id in HARD_RULES and rule_id not in blockers:
            blockers.append(rule_id)
    if (body.get("relevance") or {}).get("unsupported_claims"):
        blockers.append("unsupported_claims")
    return blockers


def advisory_only(evaluation: dict | None) -> bool:
    body = evaluation or {}
    if body.get("overall_pass"):
        return True
    return not hard_blockers(body)


def evaluation_summary(evaluation: dict | None, *, disposition: str | None = None) -> dict:
    body = evaluation or {}
    passed = bool(body.get("overall_pass"))
    return {
        "overall_pass": passed,
        "hard_blockers": hard_blockers(body),
        "disposition": disposition or ("passed" if passed else "needs_human_review"),
        "advisory": advisory_only(body),
    }


def validate_comment(text: str | None, *, required: bool) -> str:
    comment = (text or "").strip()
    if required and not comment:
        raise ApprovalError("comment_required")
    if len(comment) > MAX_COMMENT:
        raise ApprovalError("comment_length")
    if comment and inspect_text(comment).contains_phi:
        raise ApprovalError("phi")
    return comment


def expected_owner(department_id: str) -> str:
    return DEPARTMENTS[department_id]["owner"]


def require_owner_map(mappings: dict) -> dict[str, dict[str, str]]:
    if set(mappings) != set(DEPARTMENT_ORDER):
        raise Part3Rejected("approver_mapping")
    seen: set[str] = set()
    cleaned: dict[str, dict[str, str]] = {}
    for department_id in DEPARTMENT_ORDER:
        item = mappings.get(department_id) or {}
        user_id = str(item.get("user_id") or "").strip()
        name = item.get("display_name")
        if not user_id or name != expected_owner(department_id) or not item.get("active", True):
            raise Part3Rejected("approver_mapping")
        if user_id in seen:
            raise Part3Rejected("approver_mapping")
        seen.add(user_id)
        cleaned[department_id] = {"user_id": user_id, "display_name": name}
    return cleaned


def validate_decision(state: dict, decision: dict) -> None:
    kind = decision.get("decision")
    if kind not in DECISIONS:
        raise ApprovalError("decision")
    if not decision.get("event_id"):
        raise ApprovalError("event")
    actor_id = str(decision.get("actor_id") or "")
    if actor_id != str(state.get("owner_user_id") or ""):
        raise ApprovalError("owner")
    if decision.get("content_version") != state.get("content_version"):
        raise ApprovalError("stale_version")
    if decision.get("content_hash") != state.get("content_hash"):
        raise ApprovalError("stale_hash")
    expected_checkpoint = state.get("checkpoint_id")
    supplied_checkpoint = decision.get("checkpoint_id")
    if expected_checkpoint and supplied_checkpoint and supplied_checkpoint != expected_checkpoint:
        raise ApprovalError("stale_checkpoint")
    expected_record = state.get("approval_version")
    supplied_record = decision.get("approval_version")
    if expected_record is not None and supplied_record is not None and supplied_record != expected_record:
        raise ApprovalError("stale_approval")
    allowed = list(state.get("allowed_decisions") or [])
    if kind not in allowed:
        raise ApprovalError("decision")
    if kind in {"reject", "request_changes"}:
        if decision.get("reason_code") not in REASON_CODES:
            raise ApprovalError("reason")
        if not decision.get("comment_accepted"):
            validate_comment(decision.get("comment"), required=True)
    elif not decision.get("comment_accepted"):
        validate_comment(decision.get("comment"), required=False)
    summary = state.get("evaluation_summary") or {}
    if kind == "approve":
        if state.get("hard_blocked") or summary.get("hard_blockers") or state.get("privacy_blocked"):
            raise ApprovalError("hard_block")
        if state.get("conflict_triggers"):
            raise ApprovalError("conflict")
        if not summary.get("overall_pass") and not decision.get("advisory_justified"):
            raise ApprovalError("justification")
    if (
        kind == "request_changes"
        and "capacity-vs-population" in (state.get("conflict_triggers") or [])
        and state.get("department_id") == "revenue"
    ):
        action = decision.get("resolution_action")
        if action not in RESOLUTION_ACTIONS:
            raise ApprovalError("resolution")
        if action == "reduce_proposed_population" and not isinstance(decision.get("proposed_population"), int):
            raise ApprovalError("resolution")
        if action == "add_capacity_assumption" and not isinstance(decision.get("assumed_capacity"), int):
            raise ApprovalError("resolution")


def safe_decision(decision: dict) -> dict:
    """Drop comment text before it can enter a checkpoint."""

    return {
        "event_id": decision.get("event_id"),
        "decision": decision.get("decision"),
        "content_version": decision.get("content_version"),
        "content_hash": decision.get("content_hash"),
        "actor_id": str(decision.get("actor_id") or ""),
        "reason_code": decision.get("reason_code"),
        "resolution_action": decision.get("resolution_action"),
        "proposed_population": decision.get("proposed_population"),
        "assumed_capacity": decision.get("assumed_capacity"),
        "approval_version": decision.get("approval_version"),
        "checkpoint_id": decision.get("checkpoint_id"),
        "advisory_justified": bool(decision.get("advisory_justified")),
        "comment_accepted": True,
    }


_BAA = re.compile(r"\bBAA\b")
_DPA = re.compile(r"\bDPA\b")


def has_baa(text: str) -> bool:
    upper = (text or "").upper()
    return "BUSINESS ASSOCIATE" in upper or _BAA.search(upper) is not None


def has_dpa(text: str) -> bool:
    upper = (text or "").upper()
    return "DATA PROCESSING" in upper or _DPA.search(upper) is not None


def has_uk_gdpr(text: str) -> bool:
    return "UK GDPR" in (text or "").upper()
