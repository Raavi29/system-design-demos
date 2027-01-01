import socket
import threading

import pytest
from werkzeug.serving import make_server

from upstream.app import create_app as make_upstream
from weir.gateway import create_app


def free_port() -> int:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class Server:
    def __init__(self, app, port):
        self.srv = make_server("127.0.0.1", port, app, threaded=True)
        self.thread = threading.Thread(target=self.srv.serve_forever, daemon=True)
    def __enter__(self):
        self.thread.start()
        return self
    def __exit__(self, *a):
        self.srv.shutdown()


@pytest.fixture
def two_backends():
    import os
    p1, p2 = free_port(), free_port()
    os.environ["INSTANCE_NAME"] = "one"
    app1 = make_upstream()
    os.environ["INSTANCE_NAME"] = "two"
    app2 = make_upstream()
    os.environ.pop("INSTANCE_NAME", None)
    with Server(app1, p1), Server(app2, p2):
        yield [f"http://127.0.0.1:{p1}", f"http://127.0.0.1:{p2}"]


def gateway(upstreams, **cfg):
    config = {
        "routes": {"notes": {"prefix": "/notes", "upstreams": upstreams}},
        "rate_limit": cfg.get("rate_limit", {"limit": 1000, "window": 60}),
        "health": cfg.get("health", {"fail_threshold": 1, "cooldown": 10}),
        "upstream_timeout": 2,
    }
    app = create_app(config)
    app.testing = True
    return app.test_client()


def test_round_robin_spreads_across_backends(two_backends):
    c = gateway(two_backends)
    served = set()
    for _ in range(4):
        r = c.get("/notes")
        assert r.status_code == 200
        served.add(r.headers["X-Upstream"])
    assert served == set(two_backends)   # both were used


def test_post_is_proxied_with_body(two_backends):
    c = gateway(two_backends)
    r = c.post("/notes", json={"text": "buy milk"})
    assert r.status_code == 201
    assert r.get_json()["note"]["text"] == "buy milk"
    assert "X-Upstream" in r.headers


def test_upstream_4xx_is_passed_through(two_backends):
    c = gateway(two_backends)
    r = c.post("/notes", json={"text": "   "})   # blank -> 400 from the backend
    assert r.status_code == 400
    assert "X-Upstream" in r.headers   # the backend answered; it's alive


def test_unknown_route_is_404(two_backends):
    c = gateway(two_backends)
    assert c.get("/nope").status_code == 404


def test_rate_limit_returns_429(two_backends):
    c = gateway(two_backends, rate_limit={"limit": 2, "window": 60})
    assert c.get("/notes").status_code == 200
    assert c.get("/notes").status_code == 200
    r = c.get("/notes")
    assert r.status_code == 429
    assert int(r.headers["Retry-After"]) >= 1


def test_dead_upstream_is_ejected_and_traffic_still_flows(two_backends):
    good = two_backends[0]
    dead = f"http://127.0.0.1:{free_port()}"   # nothing listening here
    c = gateway([good, dead])
    # several requests: every one should still succeed, via the good upstream
    for _ in range(5):
        r = c.get("/notes")
        assert r.status_code == 200
        assert r.headers["X-Upstream"] == good
    health = c.get("/_weir/health").get_json()["upstreams"]
    assert health[dead]["healthy"] is False


def test_weir_routes_endpoint(two_backends):
    c = gateway(two_backends)
    routes = c.get("/_weir/routes").get_json()
    assert routes["notes"]["prefix"] == "/notes"
    assert routes["notes"]["upstreams"] == two_backends
