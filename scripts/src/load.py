"""Reexport the shared CSV loader."""

from __future__ import annotations

import sys
from pathlib import Path

_PKG = Path(__file__).resolve().parents[2] / "packages" / "shared" / "incident_rules"
if str(_PKG) not in sys.path:
    sys.path.insert(0, str(_PKG))

from incident_rules.load import (  # noqa: E402
    LoadError,
    load_incidents,
    load_incidents_from_bytes,
    load_incidents_from_text,
)

__all__ = [
    "LoadError",
    "load_incidents",
    "load_incidents_from_bytes",
    "load_incidents_from_text",
]
