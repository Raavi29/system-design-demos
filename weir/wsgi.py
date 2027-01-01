"""WSGI entrypoint for gunicorn: builds the app from $WEIR_CONFIG (default file)."""
import os

from .gateway import create_app, load_config

app = create_app(load_config(os.environ.get("WEIR_CONFIG", "weir.config.json")))
