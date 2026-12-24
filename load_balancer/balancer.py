"""
System Design — Task 3: round-robin load balancer.

RoundRobinBalancer picks backends one after another, cycling back to the first.
The Flask proxy forwards each incoming request to the next backend (using the
stdlib urllib, so no extra dependency). The round-robin logic is a separate
class so it can be unit-tested without live servers.

Run (after starting the 3 servers):  python balancer.py
Then:  curl http://localhost:5100/   (repeat — watch it cycle 1,2,3,1,2,3…)
"""
from urllib.request import urlopen

from flask import Flask, Response

BACKENDS = [
    "http://localhost:5101",
    "http://localhost:5102",
    "http://localhost:5103",
]


class RoundRobinBalancer:
    def __init__(self, backends):
        if not backends:
            raise ValueError("need at least one backend")
        self.backends = list(backends)
        self._i = -1

    def next_server(self) -> str:
        self._i = (self._i + 1) % len(self.backends)
        return self.backends[self._i]


def create_app(balancer: RoundRobinBalancer = None):
    app = Flask(__name__)
    balancer = balancer or RoundRobinBalancer(BACKENDS)

    @app.get("/")
    def proxy():
        target = balancer.next_server()
        try:
            with urlopen(target + "/", timeout=5) as r:  # noqa: S310 (study tool)
                body = r.read()
            return Response(body, headers={"X-Served-By": target})
        except Exception as e:  # noqa: BLE001
            return Response(f"backend {target} unreachable: {e}", status=502)

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5100)
