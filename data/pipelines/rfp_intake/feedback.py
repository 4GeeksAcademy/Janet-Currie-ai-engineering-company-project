"""Safe feedback for the next attempt. It names the gap and does not repeat protected text."""

from __future__ import annotations


def build_feedback(evaluation: dict) -> str:
    if evaluation.get("overall_pass"):
        return ""
    parts: list[str] = []
    for aspect_id in evaluation.get("relevance", {}).get("missing_aspects") or []:
        parts.append(f"Add the documented aspect {aspect_id} and keep unknown facts unresolved.")
    for claim in evaluation.get("relevance", {}).get("unsupported_claims") or []:
        parts.append(f"Remove the unsupported claim ({claim}).")
    if not evaluation.get("readability", {}).get("pass", True):
        parts.append("Use shorter sentences so the Flesch score reaches the floor of 40.")
    for violation in evaluation.get("compliance", {}).get("violations") or []:
        parts.append(f"Fix rule {violation['rule_id']}.")
    return " ".join(parts) or "Revise the section using only the intake facts."
