"""Generate RUNBOOK.md, SECURITY-QUESTIONNAIRE.md and HANDOFF-CHECKLIST.md from requirements and repo evidence."""
import os
import sys
from pathlib import Path

import yaml

from design.solution_design import choose, sizing

ROOT = Path(__file__).resolve().parent.parent

# Evidence is "path" or "path::text that must appear in that file". No resolvable evidence means GAP.
QUESTIONS = [
    {"q": "Is data encrypted in transit?", "answer": "", "evidence": []},
    {"q": "Is PII redacted before text reaches the model?",
     "answer": "Yes. Email, phone and SSN patterns are replaced before the model call.",
     "evidence": ["service/pipeline.py::def redact", "tests/test_service.py::test_pii_redacted_before_model"]},
    {"q": "Are API inputs validated?",
     "answer": "Yes. Shape, length and claim id format are checked and bad input gets a 400.",
     "evidence": ["service/pipeline.py::def validate_request", "tests/test_service.py::test_rejects_bad_input"]},
    {"q": "Do health endpoints avoid exposing internals?",
     "answer": "Yes. Readiness returns check names, pass or fail, and timing only.",
     "evidence": ["tests/test_service.py::test_readyz_has_timed_checks_and_no_internals"]},
    {"q": "Is data ingest idempotent?",
     "answer": "Yes. A dedupe key makes a re-sent record a no-op.",
     "evidence": ["tests/test_connectors.py::test_duplicate_rows_ingested_once"]},
    {"q": "Are records that fail ingest retained for review?",
     "answer": "Yes. They go to a dead-letter file with a reason, including after retry exhaustion.",
     "evidence": ["tests/test_connectors.py::test_retry_exhaustion_dead_letters_the_record"]},
    {"q": "Are contradictory deployment requirements rejected before design?",
     "answer": "Yes. Intake validation rejects them with a named contradiction.",
     "evidence": ["tests/test_intake.py::test_air_gapped_with_hosted_dependency_rejected"]},
    {"q": "Is the deployment choice explainable and reviewable?",
     "answer": "Yes. Ordered rules, the rule that fired and each rejected alternative are printed.",
     "evidence": ["design/solution_design.py::RULES",
                  "tests/test_design.py::test_changing_one_requirement_changes_the_design"]},
    {"q": "Is there a documented rollback procedure?",
     "answer": "Yes. The runbook carries a rollback section for the chosen pattern.",
     "evidence": ["handoff/generate.py::## Rollback"]},
    {"q": "Are acceptance criteria agreed up front and checked automatically?",
     "answer": "Yes. Accuracy, latency and PII criteria are evaluated on a golden set, and a planted regression fails them.",
     "evidence": ["poc/criteria.yaml::zero_pii", "tests/test_poc.py::test_planted_accuracy_regression_fails"]},
    {"q": "Is a PII leak in an output detected?",
     "answer": "Yes. The evaluation fails when an output contains a PII pattern.",
     "evidence": ["tests/test_poc.py::test_planted_pii_regression_fails"]},
    {"q": "Is the build reproducible?",
     "answer": "Yes. The runbook, questionnaire and checklist are built twice and compared byte for byte.",
     "evidence": ["scripts/verify.sh::cmp"]},
    {"q": "Does the service authenticate callers?", "answer": "", "evidence": []},
    {"q": "Is there an independent penetration test report?", "answer": "", "evidence": []},
    {"q": "Is there a third-party attestation such as SOC 2 or ISO 27001?", "answer": "", "evidence": []},
]

DEPLOY = {
    "multi_tenant_saas": [
        "Deploy the service to the shared cluster with tenant id scoping enabled.",
        "Load the tenant's claims through the connectors.",
        "Run `python3 -m poc.eval` against the tenant data."],
    "single_tenant_vpc": [
        "Provision the dedicated VPC and peer it to the customer network.",
        "Deploy the service replicas sized in SOLUTION-DESIGN.md.",
        "Load claims through the connectors, then run `python3 -m poc.eval`."],
    "on_prem_air_gapped": [
        "Transfer the release bundle and model files by offline media and verify checksums.",
        "Install on the customer hosts with no outbound network, using an offline dependency mirror.",
        "Load claims through the connectors, then run `python3 -m poc.eval`."],
}
TRIAGE = [
    ("`/healthz` fails", "Is the process running and the port bound?",
     "Restart the service. If it fails twice, roll back."),
    ("`/readyz` returns 503", "Read the failing check name in the body: store or model.",
     "Store: re-run the last good ingest file. Model: check the model interface."),
    ("Many answers say they cannot answer", "Run `python3 -m poc.eval` and compare with the last release.",
     "Roll back to the previous release."),
    ("Latency above the SLO", "Compare check timing in `/readyz` and replica count with the sizing.",
     "Add replicas up to the sized value."),
    ("Dead-letter file keeps growing", "Count the reason values in the dead-letter file.",
     "Fix the source mapping, then replay the file; ingest is idempotent."),
    ("Clients get HTTP 400", "Does the body have exactly `question` and `claim_id`?", "Fix the client request."),
    ("A PII pattern appears in an output", "Run `python3 -m poc.eval` and read the zero_pii line.",
     "Stop traffic, roll back, and treat it as an incident."),
]


def render_questionnaire(questions, root):
    def resolves(tok):
        path, _, needle = tok.partition("::")
        target = Path(root) / path
        return target.is_file() and (not needle or needle in target.read_text(encoding="utf-8"))

    lines = ["# Security questionnaire: Contoso Claims Co. (fictional)", "",
             "Synthetic engagement. Each answer cites the file or test it rests on.",
             "A question with no resolvable evidence is printed as GAP and is not answered.", "",
             "| # | Question | Answer | Evidence |", "|---|---|---|---|"]
    for i, item in enumerate(questions, 1):
        ev = item["evidence"]
        if ev and all(resolves(t) for t in ev):
            cites = ", ".join(f"`{t}`" for t in ev)
            lines.append(f"| {i} | {item['q']} | {item['answer']} | {cites} |")
        else:
            lines.append(f"| {i} | {item['q']} | GAP | none |")
    return "\n".join(lines) + "\n"


def _runbook(req):
    d, s = choose(req), sizing(req)
    out = [f"# Runbook: {req['customer']}", "", f"Pattern: `{d.pattern}`. Replicas: {s['replicas']}.", "",
           "## Deploy", ""]
    out += [f"{i}. {step}" for i, step in enumerate(DEPLOY[d.pattern], 1)]
    out += ["", "## Rollback", "",
            "1. Stop routing traffic to the new release.",
            "2. Redeploy the previous release artifact.",
            "3. Run `/readyz` and `python3 -m poc.eval`; both must pass before traffic returns.",
            "4. Keep the dead-letter file; ingest is idempotent so replay is safe.", "",
            "## On-call triage", "", "| Symptom | Check | Fix |", "|---|---|---|"]
    out += [f"| {a} | {b} | {c} |" for a, b, c in TRIAGE]
    return "\n".join(out) + "\n"


def _checklist(req, gaps):
    items = [
        "Customer signs off `poc/criteria.yaml`.",
        "`SOLUTION-DESIGN.md` reviewed and its open questions answered.",
        "Runbook deploy steps rehearsed once in a staging environment.",
        "On-call owner named for each triage row.",
        f"Security questionnaire: {gaps} open GAP items resolved or accepted in writing by the customer.",
        "Stub model replaced by a customer-approved model behind the same interface; `python3 -m poc.eval` rerun.",
        f"Authentication added for identity provider `{req['identity_provider']}` (the service has none today).",
        "Owner named for reviewing the dead-letter file."]
    return "\n".join([f"# Handoff checklist: {req['customer']}", ""] + [f"- [ ] {x}" for x in items]) + "\n"


def generate(req, root=ROOT):
    q = render_questionnaire(QUESTIONS, root)
    return {"RUNBOOK.md": _runbook(req), "SECURITY-QUESTIONNAIRE.md": q,
            "HANDOFF-CHECKLIST.md": _checklist(req, q.count("| GAP |"))}


def main(argv):
    args, out_dir = list(argv), os.path.dirname(os.path.abspath(__file__))
    if "--out" in args:
        i = args.index("--out")
        out_dir = args[i + 1]
        args = args[:i] + args[i + 2:]
    req_path = args[0] if args else str(ROOT / "intake" / "requirements.yaml")
    with open(req_path, encoding="utf-8") as f:
        req = yaml.safe_load(f)
    os.makedirs(out_dir, exist_ok=True)
    for name, text in generate(req).items():
        with open(os.path.join(out_dir, name), "w", encoding="utf-8") as f:
            f.write(text)
        print(f"wrote {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
