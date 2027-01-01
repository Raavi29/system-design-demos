"""Run the gateway:  python -m weir --config weir.config.json --port 8080"""
from __future__ import annotations

import argparse

from .gateway import create_app, load_config


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="weir", description="A small API gateway.")
    p.add_argument("--config", default="weir.config.json")
    p.add_argument("--host", default="0.0.0.0")  # noqa: S104 (reachable inside a container)
    p.add_argument("--port", type=int, default=8080)
    args = p.parse_args(argv)
    create_app(load_config(args.config)).run(host=args.host, port=args.port)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
