"""Tests for the three system-design mini-projects.
Run:  python system-design/tests/test_system_design.py
(or:  python -m pytest system-design/tests -q)"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "load_balancer"))

from url_shortener import base62_encode, URLShortener, create_app as url_app  # noqa: E402
from rate_limiter import RateLimiter, create_app as rl_app  # noqa: E402
from balancer import RoundRobinBalancer  # noqa: E402


# --- Task 1: URL shortener ---
def test_base62_roundtrip_values():
    assert base62_encode(0) == "0"
    assert base62_encode(1) == "1"
    assert base62_encode(61) == "Z"
    assert base62_encode(62) == "10"


def test_shortener_stores_and_resolves():
    s = URLShortener()
    sid = s.shorten("https://tutedude.com")
    assert s.resolve(sid) == "https://tutedude.com"
    assert s.resolve("nope") is None


def test_shortener_ids_are_unique():
    s = URLShortener()
    ids = {s.shorten(f"https://x/{i}") for i in range(100)}
    assert len(ids) == 100


def test_shortener_api_shorten_and_redirect():
    c = url_app().test_client()
    r = c.post("/shorten", json={"url": "https://example.com"})
    assert r.status_code == 201
    sid = r.get_json()["short_id"]
    red = c.get(f"/{sid}")
    assert red.status_code == 302
    assert red.headers["Location"] == "https://example.com"


def test_shortener_api_requires_url():
    assert url_app().test_client().post("/shorten", json={}).status_code == 400


# --- Task 2: rate limiter ---
def test_rate_limiter_allows_then_blocks():
    now = [1000.0]
    rl = RateLimiter(limit=5, window=60, clock=lambda: now[0])
    assert all(rl.allow("u1") for _ in range(5))   # first 5 OK
    assert rl.allow("u1") is False                 # 6th blocked


def test_rate_limiter_resets_after_window():
    now = [1000.0]
    rl = RateLimiter(limit=5, window=60, clock=lambda: now[0])
    for _ in range(5):
        rl.allow("u1")
    now[0] += 61          # move past the window
    assert rl.allow("u1") is True


def test_rate_limiter_is_per_user():
    now = [1000.0]
    rl = RateLimiter(limit=5, window=60, clock=lambda: now[0])
    for _ in range(5):
        rl.allow("u1")
    assert rl.allow("u2") is True   # different user not affected


def test_rate_limiter_api_429():
    c = rl_app(RateLimiter(limit=2, window=60)).test_client()
    assert c.get("/data", headers={"X-User": "a"}).status_code == 200
    assert c.get("/data", headers={"X-User": "a"}).status_code == 200
    r = c.get("/data", headers={"X-User": "a"})
    assert r.status_code == 429
    assert "Too Many Requests" in r.get_json()["error"]


# --- Task 3: round-robin ---
def test_round_robin_cycles():
    b = RoundRobinBalancer(["s1", "s2", "s3"])
    picks = [b.next_server() for _ in range(7)]
    assert picks == ["s1", "s2", "s3", "s1", "s2", "s3", "s1"]


if __name__ == "__main__":
    for name, fn in sorted(globals().items()):
        if name.startswith("test_") and callable(fn):
            fn()
            print(f"PASS {name}")
    print("All system-design checks passed.")
