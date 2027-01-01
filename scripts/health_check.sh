#!/usr/bin/env bash
# Poll the gateway's health endpoint and report any ejected upstreams.
# Usage: scripts/health_check.sh [base-url]
set -euo pipefail
BASE="${1:-http://localhost:8080}"

status=$(curl -fsS "$BASE/_weir/health") || { echo "gateway unreachable at $BASE"; exit 1; }
echo "$status" | python3 -c '
import json, sys
d = json.load(sys.stdin)
print("gateway:", d.get("status"))
bad = [u for u, s in d.get("upstreams", {}).items() if not s["healthy"]]
for u, s in d.get("upstreams", {}).items():
    mark = "UP  " if s["healthy"] else "DOWN"
    print(f"  {mark} {u}  failures={s[\"failures\"]} ejected_for={s[\"ejected_for\"]}s")
sys.exit(1 if bad else 0)
'
