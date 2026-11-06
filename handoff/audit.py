"""Independent check of a questionnaire: every answered row must cite evidence that exists."""
import re
import sys
from pathlib import Path


def audit(md, root):
    root = Path(root).resolve()
    violations, rows = [], 0
    for line in md.splitlines():
        if not (line.startswith("| ") and line[2:3].isdigit()):
            continue
        rows += 1
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        num, answer, evidence = cells[0], cells[2], cells[3] if len(cells) > 3 else ""
        if answer == "GAP":
            continue
        tokens = re.findall(r"`([^`]+)`", evidence)
        if not tokens:
            violations.append(f"row {num}: answered without evidence")
        for tok in tokens:
            path, _, needle = tok.partition("::")
            target = (root / path).resolve()
            if root not in target.parents or not target.is_file():
                violations.append(f"row {num}: evidence file missing: {path}")
            elif needle and needle not in target.read_text(encoding="utf-8"):
                violations.append(f"row {num}: evidence text not found in {path}: {needle}")
    if rows == 0:
        violations.append("no questionnaire rows found")
    return violations


def main(argv):
    if len(argv) != 2:
        print("usage: python3 -m handoff.audit QUESTIONNAIRE.md ROOT", file=sys.stderr)
        return 1
    v = audit(Path(argv[0]).read_text(encoding="utf-8"), argv[1])
    for x in v:
        print(f"AUDIT FAIL: {x}")
    if not v:
        print("questionnaire audit OK: every answered row cites existing evidence")
    return 1 if v else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
