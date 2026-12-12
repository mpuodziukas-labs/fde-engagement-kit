import json
from pathlib import Path

import pytest

from connectors.ingest import Pipeline, RetryExhausted, Store, TransientError, check_unique, with_retry

HEADER = "Claim Number,Policyholder,Status,Amount,Adjuster,Filed\n"
GOOD = "CLM-2001,Pat Sample,OPEN,12.50,Adjuster A,2026-03-01\n"


def make(tmp_path, **kw):
    store = Store()
    return Pipeline(store, tmp_path / "dead.jsonl", sleep=kw.pop("sleep", lambda s: None), **kw), store


def dead(tmp_path):
    p = tmp_path / "dead.jsonl"
    return [json.loads(x) for x in p.read_text().splitlines()] if p.exists() else []


def test_csv_maps_schema_and_converts_amount(tmp_path):
    # covers: R4
    pipe, store = make(tmp_path)
    res = pipe.ingest_csv(HEADER + GOOD)
    assert res == {"accepted": 1, "duplicate": 0, "dead_lettered": 0}
    assert store.rows[0] == {
        "claim_id": "CLM-2001", "policyholder": "Pat Sample", "status": "OPEN",
        "amount_cents": 1250, "adjuster": "Adjuster A", "filed_date": "2026-03-01",
    }


@pytest.mark.parametrize("row,reason", [
    (",Pat,OPEN,1.00,Adjuster A,2026-03-01\n", "claim_id"),
    ("CLM-2002,Pat,SETTLED,1.00,Adjuster A,2026-03-01\n", "status"),
    ("CLM-2003,Pat,OPEN,-5.00,Adjuster A,2026-03-01\n", "amount"),
    ("CLM-2004,Pat,OPEN,abc,Adjuster A,2026-03-01\n", "amount"),
    ("CLM-2005,Pat,OPEN,1.00,Adjuster A,03/01/2026\n", "filed_date"),
    ("CLM-2006,Pat,OPEN,1.00\n", "column_count"),
    ("CLM-2007,Pat,OPEN,1.00,Adjuster A,2026-03-01,extra\n", "column_count"),
])
def test_malformed_rows_dead_lettered_and_good_rows_survive(tmp_path, row, reason):
    # covers: R4
    pipe, store = make(tmp_path)
    res = pipe.ingest_csv(HEADER + row + GOOD)
    assert res == {"accepted": 1, "duplicate": 0, "dead_lettered": 1}
    recs = dead(tmp_path)
    assert len(recs) == 1 and reason in recs[0]["reason"] and recs[0]["source"] == "csv"
    assert [r["claim_id"] for r in store.rows] == ["CLM-2001"]


def test_missing_header_column_dead_letters_the_file(tmp_path):
    # covers: R4
    pipe, store = make(tmp_path)
    res = pipe.ingest_csv("Claim Number,Status\nCLM-1,OPEN\n")
    assert res["accepted"] == 0 and res["dead_lettered"] == 1
    assert "missing_columns" in dead(tmp_path)[0]["reason"]


def test_duplicate_rows_ingested_once(tmp_path):
    # covers: R5
    pipe, store = make(tmp_path)
    assert pipe.ingest_csv(HEADER + GOOD + GOOD)["duplicate"] == 1
    again = pipe.ingest_csv(HEADER + GOOD)
    assert again == {"accepted": 0, "duplicate": 1, "dead_lettered": 0}
    assert len(store.rows) == 1
    assert check_unique(store) == []


def test_same_key_different_content_is_a_conflict(tmp_path):
    # covers: R5
    pipe, store = make(tmp_path)
    pipe.ingest_csv(HEADER + GOOD)
    res = pipe.ingest_csv(HEADER + GOOD.replace("12.50", "99.00"))
    assert res["dead_lettered"] == 1 and "conflict" in dead(tmp_path)[0]["reason"]
    assert store.rows[0]["amount_cents"] == 1250


def test_webhook_object_list_and_mapping(tmp_path):
    # covers: R4
    pipe, store = make(tmp_path)
    one = {"id": "CLM-3001", "holder": "Q", "state": "PENDING", "amount_usd": 410.1, "owner": "Adjuster B", "filed_at": "2026-03-02"}
    assert pipe.ingest_webhook(json.dumps(one))["accepted"] == 1
    two = [dict(one, id="CLM-3002"), one]
    assert pipe.ingest_webhook(json.dumps(two)) == {"accepted": 1, "duplicate": 1, "dead_lettered": 0}
    assert store.rows[0]["amount_cents"] == 41010


def test_webhook_malformed_json_and_bad_shape(tmp_path):
    # covers: R4
    pipe, store = make(tmp_path)
    assert pipe.ingest_webhook("{not json")["dead_lettered"] == 1
    assert pipe.ingest_webhook("42")["dead_lettered"] == 1
    assert pipe.ingest_webhook(json.dumps([{"id": "CLM-3003"}]))["dead_lettered"] == 1
    assert store.rows == []
    assert all(r["source"] == "webhook" for r in dead(tmp_path))


def test_retry_succeeds_after_transient_failures_with_backoff():
    # covers: R6
    calls, sleeps = [], []

    def flaky():
        calls.append(1)
        if len(calls) < 3:
            raise TransientError("blip")
        return "ok"

    assert with_retry(flaky, attempts=3, base_delay=0.05, sleep=sleeps.append) == "ok"
    assert sleeps == [0.05, 0.1]


def test_retry_exhaustion_raises():
    # covers: R6
    sleeps = []

    def always():
        raise TransientError("down")

    with pytest.raises(RetryExhausted):
        with_retry(always, attempts=3, base_delay=0.05, sleep=sleeps.append)
    assert sleeps == [0.05, 0.1]


def test_retry_exhaustion_dead_letters_the_record(tmp_path):
    # covers: R6
    store = Store()

    def writer(rec):
        raise TransientError("sink down")

    sleeps = []
    pipe = Pipeline(store, tmp_path / "dead.jsonl", writer=writer, sleep=sleeps.append)
    res = pipe.ingest_csv(HEADER + GOOD)
    assert res == {"accepted": 0, "duplicate": 0, "dead_lettered": 1}
    assert "retry_exhausted" in dead(tmp_path)[0]["reason"]
    assert store.rows == [] and sleeps == [0.05, 0.1]


def test_failed_write_does_not_burn_the_dedupe_key(tmp_path):
    # covers: R5
    store, state = Store(), {"fail": True}

    def writer(rec):
        if state["fail"]:
            raise TransientError("x")
        store.add(rec)

    pipe = Pipeline(store, tmp_path / "dead.jsonl", writer=writer, sleep=lambda s: None)
    pipe.ingest_csv(HEADER + GOOD)
    state["fail"] = False
    assert pipe.ingest_csv(HEADER + GOOD)["accepted"] == 1


def test_check_unique_flags_a_double_ingest():
    # covers: R5
    s = Store()
    rec = {"claim_id": "CLM-1"}
    s.rows.extend([rec, dict(rec)])
    assert check_unique(s)


def test_sample_files_ingest_to_expected_counts(tmp_path):
    # covers: R4
    root = Path(__file__).resolve().parent.parent / "connectors" / "sample"
    pipe, store = make(tmp_path)
    c = pipe.ingest_csv((root / "claims.csv").read_text())
    w = pipe.ingest_webhook((root / "webhook.json").read_text())
    assert c == {"accepted": 10, "duplicate": 1, "dead_lettered": 2}
    assert w == {"accepted": 2, "duplicate": 1, "dead_lettered": 0}
    assert len(store.rows) == 12
