"""Per-client rate limiting with a sliding window and an injectable clock."""
from __future__ import annotations

import time
from collections import defaultdict


class RateLimiter:
    """Allow up to `limit` requests per `window` seconds, per client key."""

    def __init__(self, limit: int = 60, window: float = 60.0, clock=time.time):
        if limit < 1:
            raise ValueError("limit must be >= 1")
        self.limit = limit
        self.window = window
        self.clock = clock
        self._hits: dict[str, list[float]] = defaultdict(list)

    def check(self, client: str) -> tuple[bool, float]:
        """Return (allowed, retry_after_seconds). retry_after is 0 when allowed."""
        now = self.clock()
        recent = [t for t in self._hits[client] if now - t < self.window]
        self._hits[client] = recent
        if len(recent) >= self.limit:
            retry_after = self.window - (now - recent[0])
            return False, max(0.0, retry_after)
        recent.append(now)
        return True, 0.0
