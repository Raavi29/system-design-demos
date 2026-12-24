"""
System Design — Task 1: URL Shortener Lite.

POST /shorten  {"url": "https://..."}  -> {"short_id": "...", "short_url": "..."}
GET  /<short_id>                        -> 302 redirect to the original URL

Uses Base62 ids and an in-memory store. The logic lives in a class so it can be
unit-tested without starting the server.
Run the API:  python url_shortener.py   (then POST to http://localhost:5001/shorten)
"""
from flask import Flask, jsonify, redirect, request

BASE62 = "0123456789abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ"


def base62_encode(num: int) -> str:
    """Turn an integer counter into a short Base62 string (0 -> '0')."""
    if num == 0:
        return BASE62[0]
    chars = []
    while num > 0:
        num, rem = divmod(num, 62)
        chars.append(BASE62[rem])
    return "".join(reversed(chars))


class URLShortener:
    def __init__(self):
        self._store = {}     # short_id -> long_url
        self._counter = 0

    def shorten(self, url: str) -> str:
        if not url:
            raise ValueError("url is required")
        self._counter += 1
        short_id = base62_encode(self._counter)
        self._store[short_id] = url
        return short_id

    def resolve(self, short_id: str):
        return self._store.get(short_id)


def create_app():
    app = Flask(__name__)
    shortener = URLShortener()

    @app.post("/shorten")
    def shorten():
        data = request.get_json(silent=True) or {}
        try:
            short_id = shortener.shorten(data.get("url", ""))
        except ValueError as e:
            return jsonify(error=str(e)), 400
        return jsonify(short_id=short_id,
                       short_url=request.host_url + short_id), 201

    @app.get("/<short_id>")
    def go(short_id):
        url = shortener.resolve(short_id)
        if not url:
            return jsonify(error="unknown short id"), 404
        return redirect(url, code=302)

    return app


if __name__ == "__main__":
    create_app().run(host="0.0.0.0", port=5001)
