"""The gateway itself: one Flask app that proxies to upstreams with load
balancing, per-client rate limiting, health-based ejection and access logging.
"""
from __future__ import annotations

import json
import logging
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from flask import Flask, Response, jsonify, request

from .balancer import RoundRobinPool
from .health import HealthTracker
from .ratelimit import RateLimiter
from .router import Route, Router

# Headers we must not copy straight through a proxy.
HOP_BY_HOP = {
    "connection", "keep-alive", "proxy-authenticate", "proxy-authorization",
    "te", "trailers", "transfer-encoding", "upgrade", "host", "content-length",
}

log = logging.getLogger("weir.access")


def load_config(path: str | Path) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _build(config: dict) -> tuple[Router, RateLimiter, HealthTracker, float]:
    routes = [
        Route(name, spec["prefix"], RoundRobinPool(spec["upstreams"]),
              strip_prefix=spec.get("strip_prefix", False))
        for name, spec in config["routes"].items()
    ]
    rl = config.get("rate_limit", {})
    limiter = RateLimiter(limit=rl.get("limit", 60), window=rl.get("window", 60.0))
    hc = config.get("health", {})
    health = HealthTracker(
        fail_threshold=hc.get("fail_threshold", 1),
        cooldown=hc.get("cooldown", 10.0),
    )
    timeout = float(config.get("upstream_timeout", 5.0))
    return Router(routes), limiter, health, timeout


def _client_key() -> str:
    return request.headers.get("X-User") or request.remote_addr or "anon"


def create_app(config: dict) -> Flask:
    app = Flask(__name__)
    router, limiter, health, timeout = _build(config)
    if not logging.getLogger().handlers:
        logging.basicConfig(stream=sys.stdout, level=logging.INFO, format="%(message)s")

    @app.get("/_weir/health")
    def weir_health():
        return jsonify(status="ok", upstreams=health.snapshot()), 200

    @app.get("/_weir/routes")
    def weir_routes():
        routes = {r.name: {"prefix": r.prefix, "upstreams": r.pool.upstreams} for r in router.routes}
        return jsonify(routes), 200

    @app.route("/<path:_any>", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    @app.route("/", methods=["GET", "POST", "PUT", "PATCH", "DELETE"])
    def proxy(_any: str = ""):
        started = time.perf_counter()
        path = request.path
        route = router.find(path)
        if route is None:
            return _log_and_return(path, None, 404, started,
                                   jsonify(error=f"no route for {path}"), 404)

        allowed, retry_after = limiter.check(_client_key())
        if not allowed:
            resp = jsonify(error="rate limit exceeded")
            resp.headers["Retry-After"] = str(int(retry_after) + 1)
            return _log_and_return(path, None, 429, started, resp, 429)

        upstream_path = route.upstream_path(path)
        body = request.get_data()
        # try healthy upstreams in turn; eject and retry on connection failure
        for _ in range(len(route.pool.upstreams)):
            target = route.pool.pick(health)
            if target is None:
                break
            url = target.rstrip("/") + upstream_path
            if request.query_string:
                url += "?" + request.query_string.decode()
            try:
                status, headers, content = _forward(url, body, timeout)
                health.record_ok(target)
                out = Response(content, status=status)
                for k, v in headers:
                    if k.lower() not in HOP_BY_HOP:
                        out.headers[k] = v
                out.headers["X-Upstream"] = target
                return _log_and_return(path, target, status, started, out, status)
            except HTTPError as e:
                # the upstream answered (4xx/5xx) — pass it through, it is alive
                health.record_ok(target)
                content = e.read()
                out = Response(content, status=e.code)
                out.headers["X-Upstream"] = target
                return _log_and_return(path, target, e.code, started, out, e.code)
            except (URLError, TimeoutError, OSError):
                health.record_fail(target)   # connection failed — try the next one
                continue

        resp = jsonify(error="no healthy upstream")
        return _log_and_return(path, None, 502, started, resp, 502)

    def _log_and_return(path, upstream, status, started, resp, code):
        ms = round((time.perf_counter() - started) * 1000, 1)
        log.info(json.dumps({
            "method": request.method, "path": path,
            "upstream": upstream, "status": status,
            "ms": ms, "client": _client_key(),
        }))
        return resp, code

    return app


def _forward(url: str, body: bytes, timeout: float):
    headers = {k: v for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP}
    headers["X-Forwarded-For"] = request.remote_addr or ""
    req = Request(url, data=body or None, headers=headers, method=request.method)  # noqa: S310
    with urlopen(req, timeout=timeout) as r:  # noqa: S310 (targets are operator-configured upstreams)
        return r.status, list(r.headers.items()), r.read()
