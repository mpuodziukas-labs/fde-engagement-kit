from pathlib import Path

from handoff.audit import audit
from handoff.generate import generate, render_questionnaire

ROOT = Path(__file__).resolve().parent.parent


def test_generates_three_deterministic_files(req):
    # covers: R12
    files = generate(req)
    assert set(files) == {"RUNBOOK.md", "SECURITY-QUESTIONNAIRE.md", "HANDOFF-CHECKLIST.md"}
    assert generate(req) == files


def test_runbook_sections_and_triage_table(req):
    # covers: R12
    rb = generate(req)["RUNBOOK.md"]
    for needle in ("## Deploy", "## Rollback", "## On-call triage", "| Symptom | Check | Fix |"):
        assert needle in rb
    assert rb.count("\n| ") >= 6


def test_runbook_follows_the_chosen_pattern(req):
    # covers: R12
    a = generate(req)["RUNBOOK.md"]
    req["deployment"]["network"] = "air_gapped"
    b = generate(req)["RUNBOOK.md"]
    assert a != b and "offline" in b.lower()


def test_questionnaire_has_15_questions_some_gaps_and_clean_audit(req):
    # covers: R12
    q = generate(req)["SECURITY-QUESTIONNAIRE.md"]
    rows = [l for l in q.splitlines() if l.startswith("| ") and l[2].isdigit()]
    assert len(rows) == 15
    gaps = [l for l in rows if "| GAP |" in l]
    assert 1 <= len(gaps) < 15
    assert audit(q, ROOT) == []


def test_question_without_evidence_is_printed_as_gap():
    # covers: R12
    qs = [{"q": "Is X true?", "answer": "Yes.", "evidence": []},
          {"q": "Is Y true?", "answer": "Yes.", "evidence": ["nope/absent.py::thing"]},
          {"q": "Is Z true?", "answer": "Yes.", "evidence": ["service/pipeline.py::def redact"]}]
    md = render_questionnaire(qs, ROOT)
    rows = [l for l in md.splitlines() if l.startswith("| ") and l[2].isdigit()]
    assert "| GAP |" in rows[0] and "| GAP |" in rows[1]
    assert "Yes." not in rows[0] and "Yes." not in rows[1] and "Yes." in rows[2]


def test_audit_flags_answered_row_with_missing_evidence():
    # covers: R12
    bad = "| # | Question | Answer | Evidence |\n|---|---|---|---|\n| 1 | Q | Yes. | `nope/absent.py::x` |\n"
    assert audit(bad, ROOT)
    no_ev = "| 1 | Q | Yes. | none |\n"
    assert audit(no_ev, ROOT)
    assert audit("no table here", ROOT)


def test_audit_flags_needle_not_in_file():
    # covers: R12
    row = "| 1 | Q | Yes. | `service/pipeline.py::zzz_not_present_zzz` |\n"
    assert audit(row, ROOT)


def test_checklist_reports_gap_count(req):
    # covers: R12
    files = generate(req)
    n = files["SECURITY-QUESTIONNAIRE.md"].count("| GAP |")
    assert f"{n} open GAP" in files["HANDOFF-CHECKLIST.md"]
    assert "- [ ]" in files["HANDOFF-CHECKLIST.md"]
