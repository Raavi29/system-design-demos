# Weir

A small API gateway. It sits in front of your backend services and regulates the
flow to them — routing each request to the right pool, spreading load across the
copies of a service, throttling clients that ask too often, and pulling a dead
backend out of rotation until it recovers. One readable Python service, with the
Docker, Kubernetes and Terraform to ship it.

```
client ──▶  weir  ──┬──▶ notes1
                    ├──▶ notes2     (round-robin over the healthy ones)
                    └──▶ notes3
               │
               ├─ rate limit per client (429 + Retry-After)
               ├─ eject a backend that stops answering, retry it after a cooldown
               └─ one JSON access-log line per request
```

## What it does

| Concern | How weir handles it |
|---|---|
| **Routing** | Longest-prefix match on the path picks a route; each route has its own pool of upstreams. |
| **Load balancing** | Round-robin across a route's upstreams, skipping any currently marked unhealthy. |
| **Rate limiting** | Sliding window per client (the `X-User` header, or the client IP). Over the limit returns `429` with a `Retry-After`. |
| **Health / circuit breaking** | A connection failure ejects an upstream after N strikes; after a cooldown it gets one trial request. Live at `/_weir/health`. |
| **Observability** | Every request logs one JSON line (method, path, upstream, status, ms, client); `scripts/log_report.py` turns a log into counts and latency percentiles. |
| **Pass-through** | Method, query, body and headers are forwarded; hop-by-hop headers are stripped; the chosen backend is returned in `X-Upstream`. A backend's own 4xx/5xx is passed straight through — only connection failures trigger ejection. |

The moving parts are split so each is unit-testable on its own:
[`ratelimit.py`](weir/ratelimit.py), [`balancer.py`](weir/balancer.py),
[`health.py`](weir/health.py) and [`router.py`](weir/router.py), tied together in
[`gateway.py`](weir/gateway.py).

## Run it locally

Start a few backends and put the gateway in front of them:

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -r upstream/requirements.txt

INSTANCE_NAME=notes1 PORT=5001 .venv/bin/python upstream/app.py &
INSTANCE_NAME=notes2 PORT=5002 .venv/bin/python upstream/app.py &
INSTANCE_NAME=notes3 PORT=5003 .venv/bin/python upstream/app.py &

.venv/bin/python -m weir --config weir.config.json --port 8080
```

```bash
curl -s localhost:8080/notes -D - | grep -i x-upstream    # cycles notes1/2/3
curl -s -X POST localhost:8080/notes -H 'content-type: application/json' -d '{"text":"buy milk"}'
curl -s localhost:8080/_weir/health                        # which upstreams are up
for i in $(seq 1 70); do curl -s -o /dev/null -w '%{http_code} ' localhost:8080/notes -H 'X-User: bob'; done  # watch 200s turn into 429s
```

## With Docker

```bash
docker compose up --build
curl localhost:8080/notes      # three backends, balanced; stop one and watch weir eject it
```

## On Kubernetes

`deploy/k8s/` has the notes backend as a 3-replica Deployment with a readiness
probe, and weir as a 2-replica Deployment reading its config from a ConfigMap and
exposed through a Service. `deploy/terraform/` brings up a single EC2 host to run
the Compose stack on.

## Tests

```bash
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/python -m pytest      # 17 tests
```

Nine unit tests cover the rate limiter (window, per-client, limits), the
round-robin pool (cycling, skipping unhealthy, all-down), the health tracker
(ejection and recovery after cooldown) and the router (longest prefix, strip).
Eight integration tests start real backend servers and drive the gateway end to
end: round-robin spread, POST proxying, 4xx pass-through, 404 routing, the `429`
path, and — the important one — a dead upstream being ejected while traffic keeps
flowing to the healthy one.

## Limits

In-memory state (rate-limit counters and health) lives per gateway process, so
two replicas rate-limit independently; a shared store like Redis is the next step.
It speaks HTTP/1.1 and buffers each response rather than streaming it, so it is
built for JSON APIs, not large downloads or websockets.

Built from two earlier practice projects — a set of system-design building blocks
and a notes API with its DevOps setup — combined into one gateway that actually
uses them.
