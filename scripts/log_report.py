#!/usr/bin/env python3
"""Summarise weir's access log (the JSON lines it prints to stdout).

    python -m weir ... > access.log
    python scripts/log_report.py access.log

Reports request counts by status and by upstream, and latency percentiles.
"""
from __future__ import annotations

import json
import sys
from collections import Counter


def main(path: str) -> int:
    statuses: Counter[int] = Counter()
    upstreams: Counter[str] = Counter()
    latencies: list[float] = []
    total = 0
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                row = json.loads(line)
            except json.JSONDecodeError:
                continue  # skip non-JSON lines (e.g. server banners)
            if "status" not in row or "ms" not in row:
                continue
            total += 1
            statuses[row["status"]] += 1
            upstreams[row.get("upstream") or "(none)"] += 1
            latencies.append(float(row["ms"]))

    if not total:
        print("no weir access-log lines found")
        return 1

    latencies.sort()
    def pct(p: float) -> float:
        return latencies[min(len(latencies) - 1, int(p / 100 * len(latencies)))]

    print(f"requests: {total}")
    print("by status:")
    for s, n in sorted(statuses.items()):
        print(f"  {s}: {n}")
    print("by upstream:")
    for u, n in upstreams.most_common():
        print(f"  {u}: {n}")
    print(f"latency ms: p50={pct(50):.1f} p95={pct(95):.1f} p99={pct(99):.1f} max={latencies[-1]:.1f}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("usage: log_report.py <access.log>", file=sys.stderr)
        raise SystemExit(2)
    raise SystemExit(main(sys.argv[1]))
