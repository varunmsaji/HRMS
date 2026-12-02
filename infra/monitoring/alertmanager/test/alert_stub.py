"""A LOCAL TEST RECEIVER for Alertmanager's webhook. It is not an operator destination.

Records every notification Alertmanager sends it so a test can read them back, and can be told to
fail the next few requests so that "a receiver is down" can be exercised. Standard library only.

    python alert_stub.py --port 19099

    POST /alerts          Alertmanager's webhook (v4 payload); answers 200, or 500 while failing
    GET  /received        everything received so far, as JSON
    DELETE /received      forget it
    POST /fail?n=2        answer the next 2 notifications with 500
    GET  /health          200
"""

import argparse
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

_lock = threading.Lock()
_received: list[dict] = []
_state = {"fail": 0, "attempts": 0}


class Handler(BaseHTTPRequestHandler):
    def _send(self, code: int, body: object = None) -> None:
        data = json.dumps(body if body is not None else {}).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/received"):
            with _lock:
                self._send(200, {"attempts": _state["attempts"], "received": list(_received)})
        else:
            self._send(200, {"ok": True})

    def do_DELETE(self) -> None:  # noqa: N802
        with _lock:
            _received.clear()
        self._send(200)

    def do_POST(self) -> None:  # noqa: N802
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(length) if length else b""
        if parsed.path == "/fail":
            with _lock:
                _state["fail"] = int(parse_qs(parsed.query).get("n", ["1"])[0])
            return self._send(200, {"failing": _state["fail"]})
        with _lock:
            _state["attempts"] += 1
            if _state["fail"] > 0:
                _state["fail"] -= 1
                return self._send(500, {"error": "stub is failing on purpose"})
            try:
                _received.append(json.loads(raw))
            except ValueError:
                _received.append({"unparseable": True})
        self._send(200)

    def log_message(self, *_args: object) -> None:  # quiet
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=19099)
    args = ap.parse_args()
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
