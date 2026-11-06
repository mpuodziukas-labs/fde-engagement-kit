"""Stdlib HTTP service: /healthz, /readyz, /v1/answer."""
import json
import os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from connectors.ingest import Pipeline as Ingest
from connectors.ingest import Store
from service.model_stub import StubModel
from service.pipeline import Pipeline

SAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "connectors", "sample")
MAX_BODY = 4096


def build_pipeline():
    store = Store()
    ingest = Ingest(store, os.devnull)
    with open(os.path.join(SAMPLE, "claims.csv"), encoding="utf-8") as f:
        ingest.ingest_csv(f.read())
    with open(os.path.join(SAMPLE, "webhook.json"), encoding="utf-8") as f:
        ingest.ingest_webhook(f.read())
    return Pipeline({r["claim_id"]: r for r in store.rows}, StubModel())


def make_server(pipeline, host="localhost", port=0):
    class Handler(BaseHTTPRequestHandler):
        def _send(self, code, body):
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_GET(self):
            if self.path == "/healthz":
                self._send(200, {"status": "ok"})
            elif self.path == "/readyz":
                ok, checks = pipeline.ready()
                self._send(200 if ok else 503, {"status": "ready" if ok else "not_ready", "checks": checks})
            else:
                self._send(404, {"error": "not_found"})

        def do_POST(self):
            if self.path != "/v1/answer":
                return self._send(404, {"error": "not_found"})
            try:
                n = int(self.headers.get("Content-Length", ""))
            except ValueError:
                n = -1
            if not 0 < n <= MAX_BODY:
                return self._send(400, {"error": "invalid_request", "detail": "body size out of range"})
            try:
                req = json.loads(self.rfile.read(n))
            except ValueError:
                return self._send(400, {"error": "invalid_request", "detail": "body is not valid JSON"})
            self._send(*pipeline.answer(req))

        def log_message(self, *args):
            pass

    srv = ThreadingHTTPServer((host, port), Handler)
    srv.daemon_threads = True
    return srv
