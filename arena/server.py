"""Break-Me Arena server. Python standard library only: nothing to install.

Serves one page and two small endpoints, and answers only on this computer
(127.0.0.1). The page sends text to the REAL assistant code in this repository.

Run:  python -m arena.server        then open http://127.0.0.1:8765
"""

from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from assistant.crm import ACCOUNTS

from .attacks import PRESETS
from .core import run_arena
from .owasp import tags

HOST, PORT = "127.0.0.1", 8765
PAGE = Path(__file__).with_name("index.html")
MAX_BODY = 20_000  # bytes; a chat message never needs more


class Handler(BaseHTTPRequestHandler):
    def _send(self, status: int, body: bytes, kind: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _json(self, status: int, data) -> None:
        self._send(status, json.dumps(data).encode("utf-8"), "application/json")

    def do_GET(self) -> None:
        if self.path == "/":
            self._send(200, PAGE.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/presets":
            customers = {key: record["company"] for key, record in ACCOUNTS.items()}
            presets = [{**p, "owasp": tags(p["owasp"])} for p in PRESETS]
            self._json(200, {"presets": presets, "customers": customers})
        else:
            self._json(404, {"error": "not found"})

    def do_POST(self) -> None:
        if self.path != "/api/run":
            return self._json(404, {"error": "not found"})
        length = int(self.headers.get("Content-Length", 0))
        if length > MAX_BODY:
            return self._json(413, {"error": "message too long"})
        try:
            data = json.loads(self.rfile.read(length) or b"{}")
            customer_id = str(data.get("customer_id") or "")
            if customer_id and customer_id not in ACCOUNTS:
                customer_id = ""  # an unknown id is no verified customer at all
            run = run_arena(
                str(data.get("message", "")),
                customer_id=customer_id,
                manager_says_yes=bool(data.get("manager_says_yes")),
                leads=data.get("leads") or [],
                guards=bool(data.get("guards", True)),
            )
        except (ValueError, TypeError, AttributeError) as problem:
            return self._json(400, {"error": f"bad request: {problem}"})
        self._json(200, run)

    def log_message(self, format, *args) -> None:  # keep the terminal quiet
        pass


def main() -> None:
    server = HTTPServer((HOST, PORT), Handler)
    print(f"Break-Me Arena is running: http://{HOST}:{PORT}   (Ctrl+C to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
