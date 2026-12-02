"""Deterministic evaluators. overall_pass is calculated here, not by a model."""

from __future__ import annotations

import re

from pipelines.rfp_intake.guidelines import FLESCH_FLOOR
from pipelines.rfp_intake.metadata import measure
from pipelines.rfp_intake.privacy import inspect_text

_AMOUNT = re.compile(r"(?:[$£]\s?\d[\d,]*(?:\.\d+)?)|\b(?:USD|GBP)\s?\d[\d,]*")
_DIGITS = re.compile(r"\d[\d,]*")
_APPROVAL = re.compile(
    r"\b(final approval|human approval|executed agreement|regulatory certification|approved by)\b",
    re.IGNORECASE,
)


def assess_readability(text: str) -> dict:
    metrics = measure(text or "")
    score = metrics.flesch_reading_ease
    if metrics.metric_status != "ok" or score is None:
        return {
            "pass": False,
            "score": score,
            "metric": "flesch_reading_ease",
            "details": ["Text is too short to score"],
        }
    passed = score >= FLESCH_FLOOR
    detail = (
        "Within the configured business-reading range"
        if passed
        else "Below the configured Flesch floor of 40"
    )
    return {"pass": passed, "score": score, "metric": "flesch_reading_ease", "details": [detail]}


def assess_relevance(draft: str, aspects: list[dict[str, str]], source: str) -> dict:
    body = (draft or "").casefold()
    missing = [item["id"] for item in aspects if item["text"].casefold() not in body]
    unsupported: list[str] = []
    source_digits = set(_DIGITS.findall(source or ""))
    for match in _AMOUNT.findall(draft or ""):
        digits = _DIGITS.findall(match)
        if digits and any(token not in source_digits for token in digits):
            unsupported.append("unsupported amount")
            break
    return {
        "pass": not missing and not unsupported,
        "missing_aspects": missing,
        "unsupported_claims": unsupported,
    }


def _violation(rule_id: str, message: str) -> dict[str, str]:
    return {"rule_id": rule_id, "message": message}


def assess_compliance(
    draft: str,
    *,
    department_id: str,
    country: str | None,
    source: str,
) -> dict:
    text = draft or ""
    privacy = inspect_text(text)
    violations: list[dict[str, str]] = []
    rule_ids = ["HC-PHI-001", "HC-NO-FABRICATION-001", "HC-NO-APPROVAL-CLAIM-001"]
    if privacy.contains_phi:
        violations.append(_violation("HC-PHI-001", "Protected information was detected."))
    source_digits = set(_DIGITS.findall(source or ""))
    for token in _DIGITS.findall(text):
        if token not in source_digits:
            violations.append(_violation("HC-NO-FABRICATION-001", "A number is not in the intake handoff."))
            break
    if _APPROVAL.search(text):
        violations.append(_violation("HC-NO-APPROVAL-CLAIM-001", "The draft claims an approval."))
    upper = text.upper()
    if department_id == "revenue" or "$" in text or "£" in text or "USD" in upper or "GBP" in upper:
        rule_ids.append("HC-CURRENCY-001")
        wrong_us = country == "US" and ("GBP" in upper or "£" in text)
        wrong_uk = country == "UK" and ("USD" in upper or "$" in text)
        if wrong_us or wrong_uk:
            violations.append(_violation("HC-CURRENCY-001", "The currency does not match the client country."))
    if department_id == "compliance" and country == "US":
        rule_ids.append("HC-US-BAA-001")
        has_baa = "BUSINESS ASSOCIATE" in upper or re.search(r"\bBAA\b", upper) is not None
        if not has_baa:
            violations.append(_violation("HC-US-BAA-001", "The US compliance section needs a BAA."))
    if department_id == "compliance" and country == "UK":
        rule_ids.append("HC-UK-DPA-001")
        has_dpa = "DATA PROCESSING" in upper or re.search(r"\bDPA\b", upper) is not None
        has_gdpr = "UK GDPR" in upper
        if not has_dpa or not has_gdpr:
            violations.append(_violation("HC-UK-DPA-001", "The UK compliance section needs a DPA and UK GDPR."))
    return {
        "pass": not violations,
        "rule_ids": rule_ids,
        "violations": violations,
        "contains_phi": privacy.contains_phi,
    }


def overall_pass(readability: dict, relevance: dict, compliance: dict) -> bool:
    return bool(
        readability.get("pass")
        and relevance.get("pass")
        and compliance.get("pass")
        and not compliance.get("contains_phi")
    )


def aggregate_evaluators(results: list[dict], *, attempt: int) -> dict:
    current = [item for item in results if item.get("attempt_number") == attempt]
    kinds = [item.get("kind") for item in current]
    if len(kinds) != len(set(kinds)) or set(kinds) != {"readability", "relevance", "compliance"}:
        raise ValueError("evaluator_results")
    by_kind = {item["kind"]: item["body"] for item in current}
    passed = overall_pass(by_kind["readability"], by_kind["relevance"], by_kind["compliance"])
    return {
        "readability": by_kind["readability"],
        "relevance": by_kind["relevance"],
        "compliance": by_kind["compliance"],
        "overall_pass": passed,
        "attempt_number": attempt,
    }
