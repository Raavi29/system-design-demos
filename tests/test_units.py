import pytest

from weir.balancer import RoundRobinPool
from weir.health import HealthTracker
from weir.ratelimit import RateLimiter
from weir.router import Route, Router


class FakeClock:
    def __init__(self): self.t = 1000.0
    def __call__(self): return self.t
    def tick(self, dt): self.t += dt


def test_rate_limiter_allows_then_blocks():
    clock = FakeClock()
    rl = RateLimiter(limit=3, window=60, clock=clock)
    assert [rl.check("a")[0] for _ in range(3)] == [True, True, True]
    allowed, retry = rl.check("a")
    assert allowed is False
    assert 0 < retry <= 60


def test_rate_limiter_window_slides():
    clock = FakeClock()
    rl = RateLimiter(limit=1, window=60, clock=clock)
    assert rl.check("a")[0] is True
    assert rl.check("a")[0] is False
    clock.tick(61)
    assert rl.check("a")[0] is True


def test_rate_limiter_is_per_client():
    rl = RateLimiter(limit=1, window=60, clock=FakeClock())
    assert rl.check("a")[0] is True
    assert rl.check("b")[0] is True   # a different client is unaffected


def test_round_robin_cycles():
    pool = RoundRobinPool(["x", "y", "z"])
    assert [pool.pick() for _ in range(4)] == ["x", "y", "z", "x"]


def test_round_robin_skips_unhealthy():
    clock = FakeClock()
    h = HealthTracker(fail_threshold=1, cooldown=10, clock=clock)
    pool = RoundRobinPool(["x", "y", "z"])
    h.record_fail("y")
    picks = [pool.pick(h) for _ in range(4)]
    assert "y" not in picks
    assert set(picks) == {"x", "z"}


def test_all_unhealthy_returns_none():
    h = HealthTracker(fail_threshold=1, cooldown=10, clock=FakeClock())
    pool = RoundRobinPool(["x"])
    h.record_fail("x")
    assert pool.pick(h) is None


def test_health_ejects_and_recovers_after_cooldown():
    clock = FakeClock()
    h = HealthTracker(fail_threshold=2, cooldown=10, clock=clock)
    h.record_fail("x")
    assert h.healthy("x") is True    # one failure, threshold is two
    h.record_fail("x")
    assert h.healthy("x") is False   # ejected
    clock.tick(11)
    assert h.healthy("x") is True    # cooldown passed, trial allowed
    h.record_ok("x")
    assert h.healthy("x") is True


def test_router_longest_prefix_and_strip():
    r = Router([
        Route("a", "/api", RoundRobinPool(["u1"])),
        Route("av1", "/api/v1", RoundRobinPool(["u2"])),
    ])
    assert r.find("/api/v1/notes").name == "av1"
    assert r.find("/api/things").name == "a"
    assert r.find("/other") is None
    route = r.find("/api/v1/notes")
    assert route.upstream_path("/api/v1/notes") == "/api/v1/notes"  # path-preserving default


def test_router_strip_prefix():
    route = Route("a", "/api", RoundRobinPool(["u1"]), strip_prefix=True)
    assert route.upstream_path("/api/notes") == "/notes"
    assert route.upstream_path("/api") == "/"


def test_rate_limiter_rejects_bad_limit():
    with pytest.raises(ValueError):
        RateLimiter(limit=0)
