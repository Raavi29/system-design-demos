"""Match a request path to a route and strip the route's prefix."""
from __future__ import annotations

from dataclasses import dataclass

from .balancer import RoundRobinPool


@dataclass
class Route:
    name: str
    prefix: str             # e.g. "/notes"
    pool: RoundRobinPool
    strip_prefix: bool = False  # drop the prefix before forwarding (upstream at root)

    def matches(self, path: str) -> bool:
        return path == self.prefix or path.startswith(self.prefix.rstrip("/") + "/")

    def upstream_path(self, path: str) -> str:
        if not self.strip_prefix:
            return path                      # path-preserving (the default)
        rest = path[len(self.prefix.rstrip("/")):]
        return rest or "/"


class Router:
    def __init__(self, routes: list[Route]):
        # longest prefix first, so "/a/b" wins over "/a"
        self.routes = sorted(routes, key=lambda r: len(r.prefix), reverse=True)

    def find(self, path: str) -> Route | None:
        for route in self.routes:
            if route.matches(path):
                return route
        return None
