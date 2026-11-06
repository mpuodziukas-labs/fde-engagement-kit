"""PoC evaluation: golden set vs agreed criteria. Exit 0 only if every criterion passes."""
import json
import math
import os
import sys
import time
from collections import namedtuple

import yaml

from service.app import build_pipeline
from service.model_stub import DegradedModel
from service.pipeline import Pipeline, pii_in

HERE = os.path.dirname(os.path.abspath(__file__))
Result = namedtuple("Result", "name passed detail")


def wilson(k, n, z=1.96):
    p = k / n
    denom = 1 + z * z / n
    center = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return round(max(0.0, center - half), 12), round(min(1.0, center + half), 12)


def p95(values):
    vals = sorted(values)
    return vals[-(-95 * len(vals) // 100) - 1]


def load_golden(path=None):
    with open(path or os.path.join(HERE, "golden.jsonl"), encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def load_criteria(path=None):
    with open(path or os.path.join(HERE, "criteria.yaml"), encoding="utf-8") as f:
        return yaml.safe_load(f)


def _pipeline(plant):
    base = build_pipeline()
    if plant == "accuracy":
        return Pipeline(base.records, DegradedModel())
    if plant == "pii":
        return Pipeline(base.records, base.model, redactor=lambda t: (t, 0))
    return base


def evaluate(cases, criteria, plant=None):
    if not cases:
        raise ValueError("empty golden set")
    pipe = _pipeline(plant)
    correct, leaks, times = 0, 0, []
    for c in cases:
        t0 = time.perf_counter()
        code, body = pipe.answer({"question": c["question"], "claim_id": c["claim_id"]})
        times.append((time.perf_counter() - t0) * 1000)
        correct += code == 200 and body["intent"] == c["expect_intent"] and body["value"] == c["expect_value"]
        leaks += pii_in(json.dumps(body))
    n = len(cases)
    lo, hi = wilson(correct, n)
    floor = criteria["accuracy"]["floor"]
    ceiling = criteria["latency_p95_ms"]["ceiling"]
    max_leaks = criteria["zero_pii"]["max_leaks"]
    p = p95(times)
    return [
        Result("accuracy", lo >= floor,
               f"{correct}/{n} = {correct / n:.3f} wilson95 [{lo:.3f}, {hi:.3f}] floor on lower bound {floor}"),
        Result("latency_p95", p <= ceiling,
               f"p95 {p:.3f} ms ceiling {ceiling} ms (wall time of the stub pipeline, not of a model)"),
        Result("zero_pii", leaks <= max_leaks, f"{leaks} of {n} outputs contain PII, max {max_leaks}"),
    ]


def main(argv):
    plant = None
    if "--plant" in argv:
        plant = argv[argv.index("--plant") + 1] if argv.index("--plant") + 1 < len(argv) else None
        if plant not in ("accuracy", "pii"):
            print("usage: python3 -m poc.eval [--plant accuracy|pii]", file=sys.stderr)
            return 2
    results = evaluate(load_golden(), load_criteria(), plant)
    for r in results:
        print(f"{r.name}: {r.detail}: {'PASS' if r.passed else 'FAIL'}")
    return 0 if all(r.passed for r in results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
