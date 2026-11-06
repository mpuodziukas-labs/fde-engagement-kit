"""Fail on em dashes, home paths, IP literals, vendor or model names, and real-client claims in any text file."""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP_DIRS = {".git", ".verify-out", "__pycache__", ".pytest_cache"}
# Vendor words are assembled from fragments so this file does not match itself.
VENDORS = ["open" + "ai", "anthro" + "pic", "clau" + "de", "gp" + "t", "gem" + "ini", "lla" + "ma", "mist" + "ral",
           "qw" + "en", "deep" + "seek", "co" + "pilot", "cohe" + "re"]
CHECKS = [
    ("em dash", re.compile(chr(8212))),
    ("home path", re.compile(r"/Us" r"ers/|/ho" r"me/\w|~" r"/")),
    ("ip literal", re.compile(r"(?<![\w.])\d{1,3}(?:\.\d{1,3}){3}(?![\w.])")),
    ("vendor or model name", re.compile(r"\b(?:" + "|".join(VENDORS) + r")", re.I)),
    ("real-client claim", re.compile(r"\b(?:former|current|my) (?:client|employer)\b", re.I)),
]


def scan_text(text):
    return [name for name, pat in CHECKS if pat.search(text)]


def main():
    scanned, bad = 0, 0
    for path in sorted(ROOT.rglob("*")):
        rel = path.relative_to(ROOT)
        if not path.is_file() or SKIP_DIRS & set(rel.parts) or path.suffix == ".pyc":
            continue
        scanned += 1
        for name in scan_text(path.read_text(encoding="utf-8", errors="replace")):
            print(f"LEAK {name}: {rel}")
            bad += 1
    if scanned == 0:
        print("LEAK CHECK FAILED: scanned zero files")
        return 1
    print(f"leak check: {scanned} files scanned, {bad} findings")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
