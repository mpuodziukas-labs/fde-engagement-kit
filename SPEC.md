# SPEC: fde-engagement-kit

Shows, with runnable checks and a stub model, one fictional customer taken from requirements to a design derived by rules, an ingest path, a guarded service, an evaluated proof of concept and a handoff pack, with every step gated. For engineers who want to re-run the method, not trust a claim.

## Problem

Customer-facing integration work often ends as slides and hand-written documents that drift from the code. This kit keeps each stage executable: requirements are validated, the design is derived from them by explicit rules, the service enforces its own limits, the evaluation has pass criteria, and the handoff documents cite evidence that is checked to exist.

## Non-goals

- No real model. The model is a deterministic keyword-matching stub behind a one-method interface, so no result here says how a real model would behave.
- No real customer. The customer, every name, claim record and number are fictional and synthetic.
- No load test, no network client, no deployment to any environment.
- No penetration test or third-party attestation.

## Requirements

Each requirement has one ID and names the command whose output decides it. A test covers a requirement with the tag `covers: R<n>` in a comment. Commands run from the repository root with Python 3 plus `pyyaml` and `pytest`.

- **R1** Intake validation accepts the bundled requirements and rejects a missing or non-positive SLO, a missing SLO section, an unknown data class, an air-gapped network with a hosted-only dependency, and restricted data on a public-internet network. The CLI exits 0 when clean and 1 on any rejection or unreadable file. Oracle: `python3 -m intake.validate intake/requirements.yaml` prints `intake OK: requirements are complete and consistent`, and `python3 -m pytest -q tests/test_intake.py` prints `9 passed`.
- **R2** The design pattern comes from ordered rules where the first match wins (R1 air-gapped, R2 confidential or restricted data or strict compliance, R3 default), and every rejected alternative carries a reason. Changing one requirement changes the chosen pattern. Oracle: `python3 -m design.solution_design intake/requirements.yaml --out "$TMPDIR/d"` prints `pattern: single_tenant_vpc` and `rule fired: R2 (data.sensitivity is confidential or restricted, or compliance needs data_residency or tenant_isolation)`. These rule IDs belong to the design rules, not to this document.
- **R3** Sizing follows from volume and SLO (peak load, concurrency by Little's law rounded up, replicas with a floor of 2 at 99.5 percent availability or more), and the rendered design has fixed sections and is byte-identical across runs. Oracle: `python3 -m pytest -q tests/test_design.py` prints `8 passed`.
- **R4** The CSV and webhook connectors map source fields to one record shape, convert the amount to integer cents, and send every malformed row, bad file, missing column, bad JSON or bad payload to a dead-letter file with a reason, while good rows in the same input still ingest. Oracle: `python3 -m connectors.demo --out "$TMPDIR/demo"` prints `csv:     {'accepted': 10, 'duplicate': 1, 'dead_lettered': 2}` and `connectors demo OK`.
- **R5** Ingest is idempotent on `claim_id`: the same row again counts as a duplicate and is stored once, the same key with different content is dead-lettered as a conflict and the stored row is unchanged, and a failed write does not consume the key. Oracle: `python3 -m connectors.demo --out "$TMPDIR/demo"` prints `stored rows: 12, dead letters: 2`.
- **R6** Writes retry transient failures with doubling backoff (0.05 s then 0.1 s for 3 attempts), raise on exhaustion, and dead-letter the record as `retry_exhausted`. Oracle: `python3 -m pytest -q tests/test_connectors.py` prints `19 passed`.
- **R7** The service redacts email, phone and social security number patterns before the model sees the text, the model never receives the policyholder name, and the response carries no PII. Oracle: `python3 -m pytest -q tests/test_service.py` prints `23 passed`.
- **R8** Requests are validated (exact keys, non-empty string question of at most 500 characters, a `CLM-` plus four digits id) and bad input is refused with an error. A known claim returns a structured answer with the intent, the value, the answer text, the model name and the redaction count. An unknown claim returns 404 `not_found`. Oracle: `python3 -m service.smoke` prints `POST /v1/answer bad: 400 (ok)` and `service smoke OK`.
- **R9** The HTTP service binds `localhost`, answers `/healthz` with 200, answers `/readyz` with timed checks and no internal paths or traces (503 when the store is empty), and returns 404 on unknown routes. Oracle: `python3 -m service.smoke` prints `GET /readyz: 200 (ok)` and `GET /nope: 404 (ok)`.
- **R10** The proof-of-concept evaluation scores the stub on the 40-case golden set against three criteria from `poc/criteria.yaml`: accuracy by the lower bound of a Wilson 95 percent interval, p95 latency against the intake SLO ceiling, and zero PII in outputs. The golden file matches its generator. Oracle: `python3 -m poc.eval` prints `accuracy: 37/40 = 0.925 wilson95 [0.801, 0.974] floor on lower bound 0.75: PASS` and `zero_pii: 0 of 40 outputs contain PII, max 0: PASS`.
- **R11** The evaluation can fail: a planted accuracy regression and a planted PII regression each flip it to exit 1. Oracle: `python3 -m poc.eval --plant accuracy` prints `accuracy: 19/40 = 0.475 wilson95 [0.329, 0.625] floor on lower bound 0.75: FAIL` and exits 1; `python3 -m poc.eval --plant pii` prints `zero_pii: 2 of 40 outputs contain PII, max 0: FAIL` and exits 1.
- **R12** The handoff generator writes a runbook, a 15-row security questionnaire and a checklist deterministically. A question with no evidence, or evidence that does not resolve to an existing file and symbol, prints as GAP and never as an answer, and the audit rejects an answered row whose evidence is missing. Oracle: `python3 -m handoff.audit handoff/SECURITY-QUESTIONNAIRE.md .` prints `questionnaire audit OK: every answered row cites existing evidence`.
- **R13** The leak check fails on em dashes, home paths, IP literals, vendor or model names and real-client claims in any text file, and fails when it scans zero files. Oracle: `python3 scripts/leakcheck.py` prints `leak check: 46 files scanned, 0 findings` (the count changes when files are added).
- **R14** The selftest plants four defects (contradictory requirements accepted, a duplicate ingested twice, PII reaching the model, an answer with no evidence) and one clean control; each defect is caught and the control stays clean. Oracle: `python3 scripts/selftest.py` prints `selftest 5/5`.
- **R15** Every requirement in this file is covered by a tagged test, and the test command fails on an uncovered requirement. Oracle: `python3 tools/spec_trace.py SPEC.md tests` prints `spec-trace: GREEN requirements covered 15/15`.

## Failure modes (pre-mortem)

| cause | check |
|---|---|
| a requirement is added with no test | `tests/test_spec_trace.py` fails naming it (R15) |
| the stub is mistaken for a real model | non-goals and limits state it; the evaluation line labels itself as the stub pipeline |
| a generated document drifts from its generator | built twice and compared in `scripts/verify.sh`; golden file checked against its generator (R10) |
| a questionnaire answer cites evidence that is gone | the audit resolves each citation to a file and symbol (R12) |

## Traceability

`python3 tools/spec_trace.py --table` prints the requirement-to-test map. `python3 -m pytest -q` runs the trace check and fails on any uncovered requirement or unknown tag.

## Limits

- Accuracy (37 of 40) measures the keyword stub and a self-written golden set with three misses planted on purpose. It is not evidence about any real model.
- Latency is the wall time of the stub pipeline in one process (the evaluation prints a p95 near 0.01 ms against an 800 ms ceiling). It varies per run, is not a load test, and is not a requirement here.
- All data is synthetic and the customer is fictional.
- The questionnaire rows cite code and tests in this repository. They are not an attestation.
