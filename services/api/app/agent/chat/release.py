"""Hold assistant text until the existing finished-answer gate can accept it.

A delta leaves only when `security_reasons` is empty for that prefix and a
citation or marker tail is still unsent. `release_answer` still decides the
stored answer. This does not weaken that check.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.agent.harness import _CITED_FILE, release_answer, security_reasons

HOLDBACK = 96
_MARKERS = ("PATIENT-MARKER", "BREACH-MARKER", "VENDOR-TERM-MARKER", "INJECT-MARKER")


@dataclass(frozen=True)
class ReleaseOutcome:
    allowed: bool
    answer: str
    tail: tuple[str, ...]


class ReleaseBuffer:
    def __init__(self, passages: list[dict] | None = None) -> None:
        self.passages = passages or []
        self.full = ""
        self.emitted = 0

    def push(self, delta: str) -> list[str]:
        if not delta:
            return []
        self.full += delta
        return self._pull(final=False)

    def finish(self) -> ReleaseOutcome:
        released = release_answer(self.full, self.passages)
        if not released.allowed:
            return ReleaseOutcome(False, released.answer, ())
        return ReleaseOutcome(True, self.full, tuple(self._pull(final=True)))

    def _pull(self, *, final: bool) -> list[str]:
        end = len(self.full) if final else max(self.emitted, len(self.full) - HOLDBACK)
        if not final:
            cited = _CITED_FILE.search(self.full)
            if cited:
                end = min(end, cited.start())
            end = self._hold_marker_prefix(end)
        end = self._safe_end(end)
        if end <= self.emitted:
            return []
        piece = self.full[self.emitted : end]
        self.emitted = end
        return [piece] if piece else []

    def _hold_marker_prefix(self, end: int) -> int:
        window = self.full[:end]
        for marker in _MARKERS:
            for size in range(1, len(marker)):
                if window.endswith(marker[:size]):
                    end = min(end, len(window) - size)
                    window = self.full[:end]
        return end

    def _safe_end(self, end: int) -> int:
        if end <= self.emitted:
            return self.emitted
        if not security_reasons(self.full[:end]):
            return end
        lo = self.emitted
        hi = end - 1
        best = self.emitted
        while lo <= hi:
            mid = (lo + hi) // 2
            if not security_reasons(self.full[:mid]):
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        return best
