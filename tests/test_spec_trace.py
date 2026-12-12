import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=120)


def test_every_requirement_is_covered():
    # covers: R15
    r = run("tools/spec_trace.py", "SPEC.md", "tests")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "spec-trace: GREEN" in r.stdout


def test_selftest_catches_planted_defects():
    # covers: R14
    r = run("scripts/selftest.py")
    assert r.returncode == 0, r.stdout + r.stderr
    assert "selftest 5/5" in r.stdout
