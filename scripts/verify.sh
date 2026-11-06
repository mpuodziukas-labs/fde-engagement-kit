#!/usr/bin/env bash
# One command: tests, every stage of the engagement, byte-identical regeneration, hygiene checks.
# `--selftest` runs the 5 planted-defect cases instead.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.." || exit 1

if [ "${1:-}" = "--selftest" ]; then
  exec python3 scripts/selftest.py
fi

OUT=.verify-out
mkdir -p "$OUT/a" "$OUT/b" "$OUT/demo"
step() { printf '\n== %s\n' "$1"; }
fail() { printf 'RED: %s\n' "$1" >&2; exit 1; }

step "pytest"
python3 -m pytest -q

step "intake validate"
python3 -m intake.validate intake/requirements.yaml

step "design (built twice, compared)"
python3 -m design.solution_design intake/requirements.yaml --out "$OUT/a"
python3 -m design.solution_design intake/requirements.yaml --out "$OUT/b" >/dev/null
cmp -s "$OUT/a/SOLUTION-DESIGN.md" "$OUT/b/SOLUTION-DESIGN.md" || fail "SOLUTION-DESIGN.md differs between two builds"
cmp -s "$OUT/a/SOLUTION-DESIGN.md" design/SOLUTION-DESIGN.md || fail "committed SOLUTION-DESIGN.md is stale"

step "connectors demo"
python3 -m connectors.demo --out "$OUT/demo"

step "service smoke"
python3 -m service.smoke

step "poc eval"
python3 -m poc.make_golden --check
python3 -m poc.eval
for plant in accuracy pii; do
  if python3 -m poc.eval --plant "$plant" >/dev/null; then
    fail "planted $plant regression did not flip the eval to FAIL"
  fi
  echo "planted $plant regression flips the eval to FAIL (expected)"
done

step "handoff (built twice, compared)"
python3 -m handoff.generate --out "$OUT/a"
python3 -m handoff.generate --out "$OUT/b" >/dev/null
for f in RUNBOOK.md SECURITY-QUESTIONNAIRE.md HANDOFF-CHECKLIST.md; do
  cmp -s "$OUT/a/$f" "$OUT/b/$f" || fail "$f differs between two builds"
  cmp -s "$OUT/a/$f" "handoff/$f" || fail "committed $f is stale"
done
python3 -m handoff.audit handoff/SECURITY-QUESTIONNAIRE.md .

step "hygiene"
python3 scripts/leakcheck.py
command -v shellcheck >/dev/null || fail "shellcheck is not installed"
shellcheck scripts/verify.sh

echo
echo GREEN
