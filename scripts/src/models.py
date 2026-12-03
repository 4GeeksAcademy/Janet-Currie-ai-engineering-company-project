"""Reexport the shared CSV record type."""

from __future__ import annotations

import sys
from pathlib import Path

_PKG = Path(__file__).resolve().parents[2] / "packages" / "shared" / "incident_rules"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))

from incident_rules.models import IncidentRecord  # noqa: E402

__all__ = ["IncidentRecord"]
