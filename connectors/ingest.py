"""CSV and webhook/JSON connectors: schema mapping, validation, idempotent ingest, retry, dead-letter file."""
import csv
import datetime
import io
import json
import os
import re
import time
from collections import Counter
from decimal import Decimal, InvalidOperation

STATUSES = {"OPEN", "APPROVED", "DENIED", "PENDING"}
CSV_MAP = {"Claim Number": "claim_id", "Policyholder": "policyholder", "Status": "status",
           "Amount": "amount", "Adjuster": "adjuster", "Filed": "filed_date"}
WEBHOOK_MAP = {"id": "claim_id", "holder": "policyholder", "state": "status",
               "amount_usd": "amount", "owner": "adjuster", "filed_at": "filed_date"}


class TransientError(Exception):
    """A write failure worth retrying."""


class RetryExhausted(Exception):
    pass


def with_retry(fn, attempts=3, base_delay=0.05, sleep=time.sleep):
    for i in range(attempts):
        try:
            return fn()
        except TransientError as e:
            if i == attempts - 1:
                raise RetryExhausted(str(e)) from e
            sleep(base_delay * 2 ** i)


class Store:
    """Append-only ledger plus an index on the dedupe key (claim_id)."""

    def __init__(self):
        self.rows = []
        self.index = {}

    def get(self, key):
        return self.index.get(key)

    def add(self, rec):
        self.rows.append(rec)
        self.index[rec["claim_id"]] = rec


def check_unique(store):
    counts = Counter(r["claim_id"] for r in store.rows)
    return [f"claim_id {k} stored {n} times" for k, n in sorted(counts.items()) if n > 1]


def _text(v):
    return v.strip() if isinstance(v, str) else None


def normalize(m):
    """Map already-renamed fields to the canonical record. Returns (record, error_field)."""
    cid = _text(m.get("claim_id"))
    if not cid or not re.fullmatch(r"CLM-\d{4}", cid):
        return None, "claim_id"
    holder = _text(m.get("policyholder"))
    if not holder:
        return None, "policyholder"
    status = _text(m.get("status"))
    if status not in STATUSES:
        return None, "status"
    raw_amount = m.get("amount")
    try:
        amount = Decimal(str(raw_amount).strip())
        if not amount.is_finite() or amount < 0 or amount != amount.quantize(Decimal("0.01")):
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        return None, "amount"
    adjuster = _text(m.get("adjuster"))
    if not adjuster:
        return None, "adjuster"
    filed = _text(m.get("filed_date"))
    try:
        if not filed or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", filed):
            raise ValueError
        datetime.date.fromisoformat(filed)
    except ValueError:
        return None, "filed_date"
    return {"claim_id": cid, "policyholder": holder, "status": status,
            "amount_cents": int(amount * 100), "adjuster": adjuster, "filed_date": filed}, None


class Pipeline:
    def __init__(self, store, dead_letter_path, writer=None, sleep=time.sleep, attempts=3, base_delay=0.05):
        self.store = store
        self.dead_letter_path = str(dead_letter_path)
        self.writer = writer or store.add
        self.sleep, self.attempts, self.base_delay = sleep, attempts, base_delay

    def _dead(self, source, locator, reason, raw, res):
        os.makedirs(os.path.dirname(os.path.abspath(self.dead_letter_path)), exist_ok=True)
        line = json.dumps({"source": source, "locator": locator, "reason": reason, "raw": raw},
                          sort_keys=True, default=str)
        with open(self.dead_letter_path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        res["dead_lettered"] += 1

    def _handle(self, mapped, source, locator, raw, res):
        rec, bad = normalize(mapped)
        if bad:
            return self._dead(source, locator, f"invalid:{bad}", raw, res)
        existing = self.store.get(rec["claim_id"])
        if existing is not None:
            if existing == rec:
                res["duplicate"] += 1
            else:
                self._dead(source, locator, "conflict:same claim_id, different content", raw, res)
            return
        try:
            with_retry(lambda: self.writer(rec), self.attempts, self.base_delay, self.sleep)
        except RetryExhausted:
            return self._dead(source, locator, "retry_exhausted", raw, res)
        res["accepted"] += 1

    def ingest_csv(self, text):
        res = {"accepted": 0, "duplicate": 0, "dead_lettered": 0}
        reader = csv.DictReader(io.StringIO(text))
        missing = sorted(set(CSV_MAP) - set(reader.fieldnames or []))
        if missing:
            self._dead("csv", 0, f"missing_columns:{','.join(missing)}", text[:200], res)
            return res
        for row in reader:
            raw = {str(k): v for k, v in row.items()}
            if None in row or any(v is None for v in row.values()):
                self._dead("csv", reader.line_num, "column_count", raw, res)
                continue
            self._handle({CSV_MAP[k]: v for k, v in row.items() if k in CSV_MAP}, "csv", reader.line_num, raw, res)
        return res

    def ingest_webhook(self, body):
        res = {"accepted": 0, "duplicate": 0, "dead_lettered": 0}
        try:
            payload = json.loads(body)
        except (ValueError, TypeError):
            self._dead("webhook", 0, "malformed_json", str(body)[:200], res)
            return res
        items = payload if isinstance(payload, list) else [payload]
        for i, item in enumerate(items):
            if not isinstance(item, dict):
                self._dead("webhook", i, "invalid_payload", item, res)
                continue
            self._handle({WEBHOOK_MAP[k]: v for k, v in item.items() if k in WEBHOOK_MAP}, "webhook", i, item, res)
        return res
