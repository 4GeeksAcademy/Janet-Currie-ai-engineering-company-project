"""Reexport the shared first-match validator."""

from __future__ import annotations

import sys
from pathlib import Path

_PKG = Path(__file__).resolve().parents[2] / "packages" / "shared" / "incident_rules"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))

from incident_rules.validate import ValidationResult, first_invalid_rule, validate_records  # noqa: E402

__all__ = ["ValidationResult", "first_invalid_rule", "validate_records"]
