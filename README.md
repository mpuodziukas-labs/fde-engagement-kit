# fde-engagement-kit

Contoso Claims Co. is a fictional customer, and this is a training scenario, not a client engagement. The kit takes that customer from requirements to a running, evaluated, handed-off LLM integration. It sits behind a deterministic stub model, with no network and no model calls.

<!-- if-then:begin sha=f6726271 -->
Fails the proof-of-concept exit criteria when a planted PII leak reaches model outputs.

| if | then | expect |
|---|---|---|
| you want to see the planted PII regression flip the exit criteria to FAIL | run `python3 -m poc.eval --plant pii` | exit 1, last lines below |

```text
accuracy: 37/40 = 0.925 wilson95 [0.801, 0.974] floor on lower bound 0.75: PASS
latency_p95: p95 0.009 ms ceiling 800 ms (wall time of the stub pipeline, not of a model): PASS
zero_pii: 2 of 40 outputs contain PII, max 0: FAIL
```

| caught | limit |
|---|---|
| accuracy 37/40 = 0.925 PASS; latency_p95 PASS; zero_pii: 2 of 40 outputs contain PII, max 0: FAIL | The model is a keyword stub and the 40-case golden set shares its author, so accuracy measures the stub only. |

Exit 1 here is the gate holding this repo's own planted cases. It does not grade any other result.
<!-- if-then:end -->

[![CI](https://github.com/mpuodziukas-labs/fde-engagement-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/mpuodziukas-labs/fde-engagement-kit/actions/workflows/ci.yml)

Shows: taking a customer from requirements to a running, evaluated, handed-off LLM integration. One fictional customer ("Contoso Claims Co."), a deterministic stub model behind an interface, no network, no model calls.

Python 3 standard library plus `pyyaml` and `pytest`.

The requirements are in `SPEC.md`; `python3 tools/spec_trace.py --table` prints the test that covers each one.

## Quickstart

```sh
make test
```

## What it shows

| Section | What it does | Solutions architect and FDE tasks it shows |
|---|---|---|
| `intake/` | Requirements file plus a validator that rejects missing SLOs, unknown data classes and contradictory constraints | Customer discovery: requirements capture, constraint triage, rejecting a contradictory requirements file before design starts |
| `design/` | Picks a deployment pattern by explicit ordered rules, prints the rule that fired and each rejected alternative, writes `SOLUTION-DESIGN.md` | Architecture options with reasons, sizing from volume and SLO, risks and open questions |
| `connectors/` | CSV and webhook connectors: schema mapping, field validation, idempotent ingest, retry with backoff, dead-letter file | Customer data integration: bad rows, duplicates and a simulated flaky sink are handled in tests |
| `service/` | Stdlib HTTP service: `/healthz`, `/readyz` with per-check timing, `/v1/answer` with validation and PII redaction before the model | Getting an integration running, health design, data-boundary control |
| `poc/` | Agreed success criteria, a 40-case synthetic golden set, PASS or FAIL per criterion with a Wilson interval, a planted regression that must fail | Proof-of-concept exit criteria agreed up front and checked by a script |
| `handoff/` | Runbook, security questionnaire (unevidenced answers print as GAP) and handoff checklist, written by `handoff/generate.py` | Stakeholder handoff to the customer's operators, security review responses tied to evidence |
| `scripts/verify.sh` | Runs everything, builds generated files twice and compares them, `--selftest` plants defects | Repeatable delivery with a gate |

## Running the kit

```
pip install pytest pyyaml
bash scripts/verify.sh            # ends with GREEN
bash scripts/verify.sh --selftest # 4 planted defects caught, 1 control clean: 5/5
```

Single stages:

```
python3 -m intake.validate intake/requirements.yaml
python3 -m design.solution_design intake/requirements.yaml
python3 -m poc.eval                    # PASS per criterion
python3 -m poc.eval --plant accuracy   # FAIL: degraded model
python3 -m poc.eval --plant pii        # FAIL: redaction disabled
python3 -m service.smoke
```

## Change one requirement, watch the design change

Set `data.sensitivity` to `internal` and drop the strict compliance needs: the chosen pattern moves from `single_tenant_vpc` (rule R2) to `multi_tenant_saas` (rule R3). Set `deployment.network` to `air_gapped` and it becomes `on_prem_air_gapped` (rule R1), and the validator rejects the same file if any dependency is `hosted_only`. `tests/test_design.py` and `tests/test_intake.py` assert both.

## Selftest

`bash scripts/verify.sh --selftest` plants four defects and runs one control. Each defect must be caught by a separate detector. The defects are contradictory requirements accepted, a duplicate row ingested twice, PII reaching the model stub, and a questionnaire answer with no evidence. The control must stay clean and non-empty. Result: 5/5.

## Prior art

- Microsoft Presidio: detects and redacts personal data in text with trained recognizers and many entity types.
- promptfoo: runs prompt and model evaluations against test cases and assertions.
- Great Expectations: declares data-quality expectations and validates tables against them.

What this adds: one fictional engagement, from intake to handoff. A script checks each stage, and the stub model keeps the run offline and repeatable.

## Failure modes

Limits first: every row below is about the stub and the synthetic fixtures, not a real model or a real customer.

| How this breaks | How the repo notices | What it does not catch |
|---|---|---|
| Contradictory requirements pass intake | `bash scripts/verify.sh --selftest` plants one; `tests/test_intake.py` | Contradictions the validator has no rule for |
| A duplicate or conflicting claim is ingested twice | `tests/test_connectors.py::test_duplicate_rows_ingested_once` and `test_same_key_different_content_is_a_conflict`; selftest plant | Duplicates that differ in the key field itself |
| Redaction misses a PII shape | `tests/test_service.py::test_pii_redacted_before_model`; the SSN mutant in `make mutants` | Any shape outside the three regular expressions (email, phone, SSN) |
| The accuracy criterion passes on a degraded model | `python3 -m poc.eval --plant accuracy` must FAIL | A real model: the stub and the golden set share one author |
| A questionnaire answer cites evidence that does not exist | `handoff/audit.py` via `tests/test_handoff.py::test_audit_flags_answered_row_with_missing_evidence`; selftest plant | Evidence that exists but does not support the answer |

## Honesty Statement

The customer is fictional and every number, name and record is synthetic. The model is a deterministic stub behind a one-method interface, so no result here says anything about how a real model would behave. This method demo shows how the work is structured and checked, not an outcome for any organization.

## Limitations

- The model is a stub with keyword matching. Accuracy here (37 of 40 on the golden set, three misses planted on purpose) measures the stub and the fixture only.
- Latency is the wall time of the stub pipeline in one process. It is not a load test and says nothing about a real model.
- The service has no authentication and no TLS. The questionnaire marks those answers as GAP rather than claiming them.
- PII redaction is three regular expressions (email, phone, SSN pattern). Recall on real customer text is unmeasured.
- The golden set is 40 synthetic cases written by the same author as the stub, so it is optimistic.
- Sizing uses a stated assumption of 4 concurrent requests per replica.
- No independent penetration test or third-party attestation exists for this kit.

## License

MIT. See `LICENSE`.
