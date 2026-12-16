import json
import threading
import urllib.error
import urllib.request

import pytest

from service.app import build_pipeline, make_server
from service.model_stub import StubModel
from service.pipeline import Pipeline, pii_in, redact, validate_request
from service.smoke import main as smoke_main

RECORDS = {"CLM-1001": {"claim_id": "CLM-1001", "policyholder": "Alex Sample-01", "status": "OPEN",
                        "amount_cents": 120000, "adjuster": "Adjuster A", "filed_date": "2026-01-05"}}
PII_TEXT = "mail jane.doe@example.test or 520-555-0142 ssn 123-45-6789"


def test_redact_removes_email_phone_ssn():
    # covers: R7
    out, n = redact(PII_TEXT)
    assert n == 3 and not pii_in(out)
    assert "[EMAIL]" in out and "[PHONE]" in out and "[SSN]" in out


def test_pii_in_detects_each_kind():
    # covers: R7
    assert pii_in("a@b.test") and pii_in("520-555-0142") and pii_in("123-45-6789")
    assert not pii_in("claim CLM-1001 is OPEN")


@pytest.mark.parametrize("obj", [
    [], "x", {}, {"question": "q"}, {"claim_id": "CLM-1001"},
    {"question": "", "claim_id": "CLM-1001"},
    {"question": "q", "claim_id": "bad"},
    {"question": "q", "claim_id": "CLM-1001", "extra": 1},
    {"question": 5, "claim_id": "CLM-1001"},
    {"question": "x" * 501, "claim_id": "CLM-1001"},
])
def test_rejects_bad_input(obj):
    # covers: R8
    ok, err = validate_request(obj)
    assert ok is None and err


def test_accepts_good_input():
    # covers: R8
    ok, err = validate_request({"question": "status?", "claim_id": "CLM-1001"})
    assert err is None and ok["claim_id"] == "CLM-1001"


def test_pii_redacted_before_model():
    # covers: R7
    model = StubModel()
    pipe = Pipeline(RECORDS, model)
    code, body = pipe.answer({"question": "what is the status? " + PII_TEXT, "claim_id": "CLM-1001"})
    assert code == 200 and body["redactions"] == 3
    assert model.seen and not any(pii_in(s) for s in model.seen)
    assert not pii_in(json.dumps(body))


def test_model_never_sees_policyholder():
    # covers: R7
    model = StubModel()
    Pipeline(RECORDS, model).answer({"question": "status?", "claim_id": "CLM-1001"})
    assert "Alex" not in json.dumps(model.seen)


def test_structured_answers():
    # covers: R8
    pipe = Pipeline(RECORDS, StubModel())
    _, s = pipe.answer({"question": "What is the status of CLM-1001?", "claim_id": "CLM-1001"})
    _, a = pipe.answer({"question": "How much is it for?", "claim_id": "CLM-1001"})
    _, j = pipe.answer({"question": "Who is the adjuster?", "claim_id": "CLM-1001"})
    _, u = pipe.answer({"question": "What is the weather?", "claim_id": "CLM-1001"})
    assert (s["intent"], s["value"]) == ("status", "OPEN")
    assert (a["intent"], a["value"]) == ("amount", 120000)
    assert (j["intent"], j["value"]) == ("adjuster", "Adjuster A")
    assert (u["intent"], u["value"]) == ("unknown", None)
    assert set(s) == {"claim_id", "intent", "value", "answer", "model", "redactions"}


def test_unknown_claim_is_404():
    # covers: R8
    code, body = Pipeline(RECORDS, StubModel()).answer({"question": "status?", "claim_id": "CLM-9999"})
    assert code == 404 and body == {"error": "not_found"}


@pytest.fixture(scope="module")
def server():
    srv = make_server(build_pipeline())
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv
    srv.shutdown()
    srv.server_close()
    t.join(timeout=5)


def call(srv, path, data=None, raw=None):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    body = raw if raw is not None else (json.dumps(data).encode() if data is not None else None)
    rq = urllib.request.Request(f"http://localhost:{srv.server_address[1]}{path}", data=body,
                                headers={"Content-Type": "application/json"})
    try:
        with opener.open(rq, timeout=5) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read())


def test_healthz(server):
    # covers: R9
    assert call(server, "/healthz") == (200, {"status": "ok"})


def test_readyz_has_timed_checks_and_no_internals(server):
    # covers: R9
    code, body = call(server, "/readyz")
    assert code == 200 and body["status"] == "ready" and body["checks"]
    for c in body["checks"]:
        assert set(c) == {"name", "ok", "ms"} and c["ok"] is True and c["ms"] >= 0
    text = json.dumps(body)
    assert "/" not in text and "Traceback" not in text and "claims.csv" not in text


def test_readyz_503_when_store_empty():
    # covers: R9
    srv = make_server(Pipeline({}, StubModel()))
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    try:
        code, body = call(srv, "/readyz")
        assert code == 503 and body["status"] == "not_ready"
        assert any(c["name"] == "store" and c["ok"] is False for c in body["checks"])
    finally:
        srv.shutdown()
        srv.server_close()


def test_answer_route_ok_and_bad_input(server):
    # covers: R8
    code, body = call(server, "/v1/answer", {"question": "What is the status?", "claim_id": "CLM-1002"})
    assert code == 200 and body["value"] == "APPROVED"
    assert call(server, "/v1/answer", {"question": "q"})[0] == 400
    assert call(server, "/v1/answer", raw=b"{not json")[0] == 400
    assert call(server, "/v1/answer", {"question": "q", "claim_id": "CLM-9999"})[0] == 404
    assert call(server, "/nope")[0] == 404


def test_server_binds_localhost_name():
    # covers: R9
    import inspect
    import service.app as app
    assert 'host="localhost"' in inspect.getsource(app.make_server)


def test_smoke_main_returns_zero():
    # covers: R9
    assert smoke_main() == 0
