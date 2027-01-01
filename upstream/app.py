"""A tiny Flask notes API — the demo backend that sits behind the gateway.

Run several copies on different ports (or as replicas in Docker/K8s) and point a
weir route at all of them. Each copy stamps its own name on the response so you
can watch the gateway spread load across them.
"""
from __future__ import annotations

import os

from flask import Flask, jsonify, request


def create_app():
    app = Flask(__name__)
    name = os.environ.get("INSTANCE_NAME", "notes")
    notes: list[dict] = []

    @app.get("/health")
    def health():
        return jsonify(status="ok", instance=name), 200

    @app.get("/notes")
    def list_notes():
        return jsonify(instance=name, notes=notes), 200

    @app.post("/notes")
    def add_note():
        data = request.get_json(silent=True) or {}
        text = (data.get("text") or "").strip()
        if not text:
            return jsonify(error="text is required"), 400
        note = {"id": len(notes) + 1, "text": text}
        notes.append(note)
        return jsonify(instance=name, note=note), 201

    return app


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5001"))
    create_app().run(host="0.0.0.0", port=port)  # noqa: S104 (reachable inside a container)
