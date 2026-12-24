"""
System Design — Task 3: a mock backend server.
Start three of them on different ports, each with its own name:
  python server.py 1 5101
  python server.py 2 5102
  python server.py 3 5103
Each responds: "Hello from Server <n>!"
"""
import sys

from flask import Flask


def create_app(name: str):
    app = Flask(__name__)

    @app.get("/")
    def hello():
        return f"Hello from Server {name}!"

    return app


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "1"
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 5101
    create_app(name).run(host="0.0.0.0", port=port)
