"""Mutation-style selftest: 4 planted defects must each be caught, 1 control must stay clean. Exit 0 only at 5/5."""
import copy
import os
import sys
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from connectors.ingest import Pipeline as Ingest  # noqa: E402
from connectors.ingest import Store, check_unique  # noqa: E402
from handoff.audit import audit  # noqa: E402
from handoff.generate import generate  # noqa: E402
from intake.validate import validate  # noqa: E402
from service.model_stub import StubModel  # noqa: E402
from service.pipeline import Pipeline, pii_in  # noqa: E402

HEADER = "Claim Number,Policyholder,Status,Amount,Adjuster,Filed\n"
ROW = "CLM-4001,Pat Sample,OPEN,12.50,Adjuster A,2026-03-01\n"
PII_Q = "status? mail jane.doe@example.test or 520-555-0142"
RECORDS = {"CLM-4001": {"claim_id": "CLM-4001", "policyholder": "Pat Sample", "status": "OPEN",
                        "amount_cents": 1250, "adjuster": "Adjuster A", "filed_date": "2026-03-01"}}


def requirements():
    with open(ROOT / "intake" / "requirements.yaml", encoding="utf-8") as f:
        return copy.deepcopy(yaml.safe_load(f))


class BlindStore(Store):
    """Planted defect: forgets every key, so the dedupe lookup never finds a duplicate."""

    def get(self, key):
        return None


def ingest_twice(store, tmp):
    pipe = Ingest(store, os.path.join(tmp, "dead.jsonl"), sleep=lambda s: None)
    pipe.ingest_csv(HEADER + ROW + ROW)
    pipe.ingest_csv(HEADER + ROW)


def planted_contradiction_accepted():
    req = requirements()
    req["deployment"]["network"] = "air_gapped"
    req["deployment"]["dependencies"][0]["hosting"] = "hosted_only"
    return bool(validate(req))  # caught = the validator rejects it


def planted_duplicate_ingested_twice():
    with tempfile.TemporaryDirectory() as tmp:
        store = BlindStore()
        ingest_twice(store, tmp)
        return bool(check_unique(store))  # caught = the uniqueness invariant flags it


def planted_pii_reaches_model():
    model = StubModel()
    Pipeline(RECORDS, model, redactor=lambda t: (t, 0)).answer({"question": PII_Q, "claim_id": "CLM-4001"})
    return any(pii_in(s) for s in model.seen)  # caught = the model-input scan sees PII


def planted_answer_without_evidence():
    md = generate(requirements())["SECURITY-QUESTIONNAIRE.md"]
    lines = md.splitlines()
    i = next(n for n, line in enumerate(lines) if line.startswith("| 1 | "))
    lines[i] = "| 1 | Is data encrypted in transit? | Yes. | `deploy/tls.conf::tls` |"
    return bool(audit("\n".join(lines) + "\n", ROOT))  # caught = the audit flags it


def control_clean():
    problems = []
    if validate(requirements()):
        problems.append("valid requirements rejected")
    with tempfile.TemporaryDirectory() as tmp:
        store = Store()
        ingest_twice(store, tmp)
        if check_unique(store) or len(store.rows) != 1:
            problems.append("clean ingest not unique")
    model = StubModel()
    code, body = Pipeline(RECORDS, model).answer({"question": PII_Q, "claim_id": "CLM-4001"})
    if code != 200 or not model.seen or any(pii_in(s) for s in model.seen):
        problems.append("clean pipeline leaked or saw nothing")
    md = generate(requirements())["SECURITY-QUESTIONNAIRE.md"]
    answered = [ln for ln in md.splitlines() if ln.startswith("| ") and ln[2:3].isdigit() and "| GAP |" not in ln]
    if audit(md, ROOT) or not answered:
        problems.append("clean questionnaire flagged or empty")
    return not problems


CASES = [("planted: contradictory requirements accepted", planted_contradiction_accepted),
         ("planted: duplicate row ingested twice", planted_duplicate_ingested_twice),
         ("planted: PII reaches the model stub", planted_pii_reaches_model),
         ("planted: questionnaire answer with no evidence", planted_answer_without_evidence),
         ("control: clean run stays clean", control_clean)]


def main():
    passed = 0
    for name, fn in CASES:
        ok = fn()
        passed += ok
        print(f"{'PASS' if ok else 'FAIL'} {name}")
    print(f"selftest {passed}/{len(CASES)}")
    return 0 if passed == len(CASES) else 1


if __name__ == "__main__":
    sys.exit(main())
