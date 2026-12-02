"""A LOCAL TEST METRICS TARGET: serves whatever text is in a file as /metrics, re-read on every
scrape, so a test can change what Prometheus sees. It stands in for the API's /metrics.

    python synthetic_target.py --file metrics.txt --port 19100
"""

import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


class Handler(BaseHTTPRequestHandler):
    path_to_file = Path("metrics.txt")

    def do_GET(self) -> None:  # noqa: N802
        try:
            body = self.path_to_file.read_bytes()
        except OSError:
            body = b""
        self.send_response(200)
        self.send_header("Content-Type", "text/plain; version=0.0.4")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, *_args: object) -> None:
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", required=True)
    ap.add_argument("--port", type=int, default=19100)
    args = ap.parse_args()
    Handler.path_to_file = Path(args.file)
    ThreadingHTTPServer(("127.0.0.1", args.port), Handler).serve_forever()
