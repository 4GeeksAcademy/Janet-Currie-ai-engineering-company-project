"""Regression for the Compose exposure recorded in the OWASP baseline."""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[3]
COMPOSE = REPO_ROOT / "docker-compose.yml"

_PORT_LINE = re.compile(r'^\s*-\s+"([^"]+)"\s*$', re.MULTILINE)


def _ui_block(text: str) -> str:
    _, _, rest = text.partition("\n  ui:\n")
    block, _, _ = rest.partition("\n  backend:\n")
    return block


def test_redis_and_qdrant_are_published_on_loopback_only() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    published = _PORT_LINE.findall(text)
    assert "127.0.0.1:6379:6379" in published
    assert "127.0.0.1:6333:6333" in published
    assert "6379:6379" not in published
    assert "6333:6333" not in published


def test_flower_is_not_published_and_its_api_is_not_forced_open() -> None:
    text = COMPOSE.read_text(encoding="utf-8")
    published = _PORT_LINE.findall(text)
    assert all("5555" not in item for item in published)
    assert "FLOWER_UNAUTHENTICATED_API" not in text


def test_ui_service_does_not_receive_the_root_env_file() -> None:
    block = _ui_block(COMPOSE.read_text(encoding="utf-8"))
    assert "env_file:" not in block
    assert "NEXT_PUBLIC_API_BASE_URL" in block
