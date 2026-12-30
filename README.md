# System design demos

Three building blocks of large websites, each as a small Python service you can
run and read: a URL shortener, a rate limiter and a load balancer.

```
system-design-demos/
├── url_shortener.py           # URL shortener (Base62 + redirect)
├── rate_limiter.py            # Rate limiter: 5 requests / minute / user
├── load_balancer/
│   ├── server.py              # A mock backend server
│   └── balancer.py            # Round-robin load balancer
└── tests/test_system_design.py  # 10 tests, all passing
```

## Run the tests

```bash
python tests/test_system_design.py        # or: python -m pytest tests -q
```

## URL shortener

`POST /shorten` with `{"url": "..."}` returns a short id; `GET /<id>` 302-redirects
to the original. Short ids come from **Base62 encoding** of an incrementing
counter (`base62_encode`), so they're short and collision-free. Store is an
in-memory dict (swap for SQLite to persist).

```bash
python url_shortener.py      # port 5001
curl -X POST localhost:5001/shorten -H 'Content-Type: application/json' -d '{"url":"https://example.com"}'
curl -i localhost:5001/1     # 302 -> https://example.com
```

## Rate limiter

`GET /data` is allowed **5 times per minute per user** (user from the `X-User`
header). The 6th request in the window returns `429 Too Many Requests`. The
`RateLimiter` keeps a list of recent timestamps per user and drops ones older
than the window — a **sliding-window** limiter. The clock is injectable, so the
tests check the window behaviour deterministically without real waiting.

## Load balancer

Three mock servers each say "Hello from Server N!". The `RoundRobinBalancer`
hands out backends in order (1, 2, 3, 1, 2, 3, …); the Flask proxy forwards each
request to the next one. Verified live — 7 requests cycle 1,2,3,1,2,3,1.

```bash
# in four terminals (or background them):
python load_balancer/server.py 1 5101
python load_balancer/server.py 2 5102
python load_balancer/server.py 3 5103
python load_balancer/balancer.py            # port 5100
curl localhost:5100/    # repeat — watch it rotate across the servers
```

## Why these three teach system design

- **URL shortener** → API design + a storage choice + an id-generation scheme.
- **Rate limiter** → protecting a service from overload (sliding window), the
  idea behind every public API's quota.
- **Load balancer** → spreading traffic so no single server is a bottleneck or a
  single point of failure — the core of horizontal scaling.

Together they're a miniature of how real systems stay fast and reliable under
load.

## About this repo

This is a worked project based on a Tutedude course, and I am still studying it. It is coursework, not original research, and nothing here was submitted to the course.
