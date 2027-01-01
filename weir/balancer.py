"""Round-robin over a route's upstreams, skipping the ones marked unhealthy."""
from __future__ import annotations

from .health import HealthTracker


class RoundRobinPool:
    def __init__(self, upstreams: list[str]):
        if not upstreams:
            raise ValueError("a route needs at least one upstream")
        self.upstreams = list(upstreams)
        self._i = -1

    def pick(self, health: HealthTracker | None = None) -> str | None:
        """Next healthy upstream in round-robin order, or None if all are down."""
        n = len(self.upstreams)
        for _ in range(n):
            self._i = (self._i + 1) % n
            candidate = self.upstreams[self._i]
            if health is None or health.healthy(candidate):
                return candidate
        return None
