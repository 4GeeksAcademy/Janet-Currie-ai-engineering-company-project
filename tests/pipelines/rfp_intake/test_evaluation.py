"""Evaluator contracts. overall_pass is application code."""

import pytest

from pipelines.rfp_intake.evaluation import (
    aggregate_evaluators,
    assess_compliance,
    assess_readability,
    assess_relevance,
    overall_pass,
)
from pipelines.rfp_intake.privacy import PHI_PATIENT_MARKER

SOURCE = "twelve month renewal option\nWhat is the budget?\nUS\nUSD\n800\n2026-08-23"
ASPECTS = [{"id": "revenue-1", "text": "twelve month renewal option"}]
EASY = (
    "The client wants a clear health service for staff at the work site. "
    "The team will state known facts and leave the unknown price open. "
    "This note uses short words so a business reader can follow it with ease. "
)


def test_readability_boundary_and_short_text() -> None:
    passing = assess_readability(EASY + "twelve month renewal option")
    assert passing["pass"] is True
    assert passing["score"] >= 40
    assert assess_readability("Too short.")["pass"] is False


def test_relevance_reports_missing_aspect_and_unsupported_amount() -> None:
    missing = assess_relevance(EASY, ASPECTS, SOURCE)
    assert missing["missing_aspects"] == ["revenue-1"]
    invented = assess_relevance(EASY + "twelve month renewal option The fee is $500.", ASPECTS, SOURCE)
    assert invented["unsupported_claims"] == ["unsupported amount"]


def test_compliance_catches_phi_currency_baa_and_approval() -> None:
    phi = assess_compliance(
        EASY + PHI_PATIENT_MARKER,
        department_id="compliance",
        country="US",
        source=SOURCE,
    )
    assert phi["contains_phi"] is True
    assert any(item["rule_id"] == "HC-PHI-001" for item in phi["violations"])
    wrong_currency = assess_compliance(
        EASY + "The fee is GBP.",
        department_id="revenue",
        country="US",
        source=SOURCE,
    )
    assert any(item["rule_id"] == "HC-CURRENCY-001" for item in wrong_currency["violations"])
    missing_baa = assess_compliance(EASY, department_id="compliance", country="US", source=SOURCE)
    assert any(item["rule_id"] == "HC-US-BAA-001" for item in missing_baa["violations"])
    uk = assess_compliance(
        EASY + "A DPA applies under UK GDPR.",
        department_id="compliance",
        country="UK",
        source=SOURCE + "\nUK\nGBP",
    )
    assert uk["pass"] is True
    approval = assess_compliance(
        EASY + "BAA and HIPAA apply. This has final approval.",
        department_id="compliance",
        country="US",
        source=SOURCE,
    )
    assert any(item["rule_id"] == "HC-NO-APPROVAL-CLAIM-001" for item in approval["violations"])


def test_overall_pass_requires_every_gate() -> None:
    readable = assess_readability(EASY)
    relevant = {"pass": True}
    clean = {"pass": True, "contains_phi": False}
    dirty = {"pass": True, "contains_phi": True}
    assert overall_pass(readable, relevant, clean) is True
    assert overall_pass(readable, {"pass": False}, clean) is False
    assert overall_pass(readable, relevant, dirty) is False


def test_aggregate_rejects_duplicate_and_stale_results() -> None:
    body = {"pass": True, "contains_phi": False, "missing_aspects": [], "unsupported_claims": []}
    current = [
        {"kind": "readability", "attempt_number": 2, "body": {**body, "score": 50}},
        {"kind": "relevance", "attempt_number": 2, "body": body},
        {"kind": "compliance", "attempt_number": 2, "body": body},
        {"kind": "readability", "attempt_number": 1, "body": body},
    ]
    combined = aggregate_evaluators(current, attempt=2)
    assert combined["overall_pass"] is True
    with pytest.raises(ValueError):
        aggregate_evaluators(current + [current[0]], attempt=2)
