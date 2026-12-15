# prevents: a test suite that stays green when source logic is broken
"""Plant single-line bugs in a copy of the repo; every one must fail the tests."""
import os
import shutil
import subprocess
import sys
import tempfile

MUTANTS = [
    ("connectors/ingest.py", "sleep(base_delay * 2 ** i)", "sleep(base_delay * 2 * i)"),
    ("connectors/ingest.py", "if existing == rec:", "if existing != rec:"),
    ("service/pipeline.py", r'SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{4}(?!\d)")',
     r'SSN = re.compile(r"(?<!\d)\d{3}-\d{2}-\d{5}(?!\d)")'),
    ("intake/validate.py", "or val <= 0:", "or val < 0:"),
    ("poc/eval.py", "def wilson(k, n, z=1.96):", "def wilson(k, n, z=1.0):"),
]


def run_tests(cwd):
    return subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"],
                          cwd=cwd, capture_output=True, text=True).returncode


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    caught = 0
    with tempfile.TemporaryDirectory() as tmp:
        for i, (rel, old, new) in enumerate(MUTANTS):
            work = os.path.join(tmp, str(i))
            shutil.copytree(root, work, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", ".verify-out"))
            path = os.path.join(work, rel)
            with open(path, encoding="utf-8") as fh:
                text = fh.read()
            if text.count(old) != 1:
                print(f"mutant {i}: anchor not found exactly once in {rel}")
                return 2
            if i == 0 and run_tests(work) != 0:
                print("baseline tests fail in the copy")
                return 2
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text.replace(old, new))
            rc = run_tests(work)
            print(f"mutant {i} {rel}: {'caught' if rc != 0 else 'SURVIVED'}")
            caught += rc != 0
    print(f"mutants {caught}/{len(MUTANTS)} caught")
    return 0 if caught == len(MUTANTS) else 1


if __name__ == "__main__":
    sys.exit(main())
