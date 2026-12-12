import importlib.util
from pathlib import Path

spec = importlib.util.spec_from_file_location("leakcheck", Path(__file__).resolve().parent.parent / "scripts" / "leakcheck.py")
leakcheck = importlib.util.module_from_spec(spec)
spec.loader.exec_module(leakcheck)

# Trigger strings are assembled from fragments so this file does not trip the check it tests.


def test_each_class_is_detected():
    # covers: R13
    assert leakcheck.scan_text("a " + chr(8212) + " b") == ["em dash"]
    assert leakcheck.scan_text("see /Us" + "ers/someone/x") == ["home path"]
    assert leakcheck.scan_text("host 10.0." + "0.1 here") == ["ip literal"]
    assert leakcheck.scan_text("uses " + "Open" + "AI models") == ["vendor or model name"]
    assert leakcheck.scan_text("a for" + "mer client of mine") == ["real-client claim"]


def test_clean_text_and_version_numbers_pass():
    # covers: R13
    assert leakcheck.scan_text("python 3.11 and version 1.2.3 on localhost") == []
