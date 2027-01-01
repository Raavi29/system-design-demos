"""Track which upstreams are healthy, ejecting ones that fail and retrying later.

A circuit-breaker in miniature: after `fail_threshold` consecutive failures an
upstream is ejected for `cooldown` seconds, then given one trial request. A
success clears the count; a failure ejects it again.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field


@dataclass
class _State:
    failures: int = 0
    ejected_until: float = 0.0


@dataclass
class HealthTracker:
    fail_threshold: int = 1
    cooldown: float = 10.0
    clock: object = field(default=time.time)
    _state: dict[str, _State] = field(default_factory=dict)

    def _s(self, upstream: str) -> _State:
        return self._state.setdefault(upstream, _State())

    def healthy(self, upstream: str) -> bool:
        s = self._s(upstream)
        if s.ejected_until and self.clock() >= s.ejected_until:
            s.ejected_until = 0.0   # cooldown passed: allow a trial request
        return s.ejected_until == 0.0

    def record_ok(self, upstream: str) -> None:
        s = self._s(upstream)
        s.failures = 0
        s.ejected_until = 0.0

    def record_fail(self, upstream: str) -> None:
        s = self._s(upstream)
        s.failures += 1
        if s.failures >= self.fail_threshold:
            s.ejected_until = self.clock() + self.cooldown

    def snapshot(self) -> dict[str, dict]:
        now = self.clock()
        out = {}
        for up, s in self._state.items():
            out[up] = {
                "healthy": self.healthy(up),
                "failures": s.failures,
                "ejected_for": max(0.0, round(s.ejected_until - now, 1)) if s.ejected_until else 0.0,
            }
        return out
