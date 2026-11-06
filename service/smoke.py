"""Start the service on an ephemeral port, hit every route, stop it. Exit 0 only if all answers match."""
import json
import sys
import threading
import urllib.error
import urllib.request

from service.app import build_pipeline, make_server


def main():
    srv = make_server(build_pipeline())
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    base = f"http://localhost:{srv.server_address[1]}"

    def call(path, data=None):
        body = json.dumps(data).encode() if data is not None else None
        rq = urllib.request.Request(base + path, data=body, headers={"Content-Type": "application/json"})
        try:
            with opener.open(rq, timeout=5) as r:
                return r.status
        except urllib.error.HTTPError as e:
            return e.code

    good = {"question": "What is the status?", "claim_id": "CLM-1001"}
    expected = [("GET /healthz", call("/healthz"), 200), ("GET /readyz", call("/readyz"), 200),
                ("POST /v1/answer", call("/v1/answer", good), 200),
                ("POST /v1/answer bad", call("/v1/answer", {"question": "q"}), 400),
                ("GET /nope", call("/nope"), 404)]
    srv.shutdown()
    srv.server_close()
    t.join(timeout=5)
    ok = True
    for name, got, want in expected:
        ok &= got == want
        print(f"{name}: {got} ({'ok' if got == want else f'expected {want}'})")
    print("service smoke OK" if ok else "service smoke FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
