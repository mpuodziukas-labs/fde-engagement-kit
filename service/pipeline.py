"""Request validation, PII redaction before the model, structured output."""
import re
import time

EMAIL = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")
PHONE = re.compile(r"(?<!\d)(?:\(\d{3}\)\s?|\d{3}[-. ])\d{3}[-. ]\d{4}(?!\d)")
PATTERNS = [("SSN", SSN), ("EMAIL", EMAIL), ("PHONE", PHONE)]
CLAIM_ID = re.compile(r"CLM-\d{4}")


def redact(text):
    count = 0
    for label, pat in PATTERNS:
        text, n = pat.subn(f"[{label}]", text)
        count += n
    return text, count


def pii_in(text):
    return any(pat.search(text) for _, pat in PATTERNS)


def validate_request(obj):
    if not isinstance(obj, dict):
        return None, "body must be a JSON object"
    if set(obj) != {"question", "claim_id"}:
        return None, "body must have exactly question and claim_id"
    q, cid = obj["question"], obj["claim_id"]
    if not isinstance(q, str) or not 1 <= len(q.strip()) <= 500:
        return None, "question must be a string of 1 to 500 characters"
    if not isinstance(cid, str) or not CLAIM_ID.fullmatch(cid):
        return None, "claim_id must look like CLM-1234"
    return {"question": q.strip(), "claim_id": cid}, None


class Pipeline:
    def __init__(self, records, model, redactor=redact):
        self.records, self.model, self.redactor = records, model, redactor

    def answer(self, req):
        clean, err = validate_request(req)
        if err:
            return 400, {"error": "invalid_request", "detail": err}
        record = self.records.get(clean["claim_id"])
        if record is None:
            return 404, {"error": "not_found"}
        prompt, redactions = self.redactor(clean["question"])
        visible = {k: v for k, v in record.items() if k != "policyholder"}
        out = self.model.complete(prompt, visible)
        return 200, {"claim_id": clean["claim_id"], "intent": out["intent"], "value": out["value"],
                     "answer": out["text"], "model": self.model.name, "redactions": redactions}

    def ready(self):
        checks = []

        def timed(name, fn):
            t0 = time.perf_counter()
            try:
                ok = bool(fn())
            except Exception:  # readiness must never leak internals
                ok = False
            checks.append({"name": name, "ok": ok, "ms": round((time.perf_counter() - t0) * 1000, 3)})

        timed("store", lambda: len(self.records) > 0)
        timed("model", lambda: self.model.complete("ping", {"claim_id": "CLM-0000"})["intent"] == "unknown")
        return all(c["ok"] for c in checks), checks
