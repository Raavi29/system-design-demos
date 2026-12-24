"""
System Design — Task 2: Rate Limiter Mini.

GET /data  -> allowed up to 5 times per minute per user, then 429:
              "Too Many Requests: Try again later."
The user is taken from an X-User header (defaults to the client IP).

The RateLimiter class takes an injectable clock so the time-window behaviour
can be tested deterministically.
"""
import time
from collections import defaultdict

from flask import Flask, jsonify, request


class RateLimiter:
    def __init__(self, limit: int = 5, window: float = 60.0, clock=time.time):
        self.limit = limit
        self.window = window
        self.clock = clock
        self._hits = defaultdict(list)   # user -> [timestamps]

    def allow(self, user: str) -> bool:
        now = self.clock()
        # keep only timestamps inside the last `window` seconds
        recent = [t for t in self._hits[user] if now - t < self.window]
        self._hits[user] = recent
        if len(recent) >= self.limit:
            return False
        recent.append(now)
        return True


def create_app(limiter: RateLimiter = None):
    app = Flask(__name__)
    limiter = limiter or RateLimiter()

    @app.get("/data")
    def data():
        user = request.headers.get("X-User") or request.remote_addr or "anon"
        if not limiter.allow(user):
            return jsonify(error="Too Many Requests: Try again later."), 429
        return jsonify(data="here is your data", user=user), 200

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5002)
