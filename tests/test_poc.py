import copy
import json
import math
from pathlib import Path

import yaml

from poc.eval import evaluate, load_criteria, load_golden, main, p95, wilson

ROOT = Path(__file__).resolve().parent.parent


def test_wilson_known_values():
    # covers: R10
    lo, hi = wilson(40, 40)
    assert math.isclose(lo, 0.9121, abs_tol=1e-3) and hi == 1.0
    lo, hi = wilson(20, 40)
    assert math.isclose(lo, 0.352, abs_tol=2e-3) and math.isclose(hi, 0.648, abs_tol=2e-3)


def test_p95_nearest_rank():
    # covers: R10
    assert p95(list(range(1, 101))) == 95
    assert p95([7]) == 7


def test_golden_set_is_40_unique_cases_with_pii():
    # covers: R10
    cases = load_golden()
    assert len(cases) == 40 and len({c["id"] for c in cases}) == 40
    assert sum(1 for c in cases if "@" in c["question"]) >= 6


def test_golden_matches_generator():
    # covers: R10
    from poc.make_golden import build
    on_disk = [json.loads(x) for x in (ROOT / "poc" / "golden.jsonl").read_text().splitlines()]
    assert build() == on_disk


def test_baseline_passes_every_criterion():
    # covers: R10
    results = evaluate(load_golden(), load_criteria())
    assert [r.name for r in results] == ["accuracy", "latency_p95", "zero_pii"]
    assert all(r.passed for r in results), [r.detail for r in results]
    assert "37/40" in results[0].detail


def test_planted_accuracy_regression_fails():
    # covers: R11
    results = {r.name: r for r in evaluate(load_golden(), load_criteria(), plant="accuracy")}
    assert not results["accuracy"].passed and results["zero_pii"].passed


def test_planted_pii_regression_fails():
    # covers: R11
    results = {r.name: r for r in evaluate(load_golden(), load_criteria(), plant="pii")}
    assert not results["zero_pii"].passed


def test_latency_criterion_can_fail():
    # covers: R10
    crit = copy.deepcopy(load_criteria())
    crit["latency_p95_ms"]["ceiling"] = 0.0
    assert not {r.name: r for r in evaluate(load_golden(), crit)}["latency_p95"].passed


def test_cli_exit_codes(capsys):
    # covers: R11
    assert main([]) == 0
    out = capsys.readouterr().out
    assert out.count("PASS") == 3 and "wilson95" in out
    assert main(["--plant", "accuracy"]) == 1
    assert "FAIL" in capsys.readouterr().out
    assert main(["--plant", "pii"]) == 1


def test_latency_ceiling_matches_intake_slo():
    # covers: R10
    req = yaml.safe_load((ROOT / "intake" / "requirements.yaml").read_text())
    assert load_criteria()["latency_p95_ms"]["ceiling"] == req["slo"]["latency_p95_ms"]
