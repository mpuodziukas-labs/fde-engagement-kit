# Security questionnaire: Contoso Claims Co. (fictional)

Synthetic engagement. Each answer cites the file or test it rests on.
A question with no resolvable evidence is printed as GAP and is not answered.

| # | Question | Answer | Evidence |
|---|---|---|---|
| 1 | Is data encrypted in transit? | GAP | none |
| 2 | Is PII redacted before text reaches the model? | Yes. Email, phone and SSN patterns are replaced before the model call. | `service/pipeline.py::def redact`, `tests/test_service.py::test_pii_redacted_before_model` |
| 3 | Are API inputs validated? | Yes. Shape, length and claim id format are checked and bad input gets a 400. | `service/pipeline.py::def validate_request`, `tests/test_service.py::test_rejects_bad_input` |
| 4 | Do health endpoints avoid exposing internals? | Yes. Readiness returns check names, pass or fail, and timing only. | `tests/test_service.py::test_readyz_has_timed_checks_and_no_internals` |
| 5 | Is data ingest idempotent? | Yes. A dedupe key makes a re-sent record a no-op. | `tests/test_connectors.py::test_duplicate_rows_ingested_once` |
| 6 | Are records that fail ingest retained for review? | Yes. They go to a dead-letter file with a reason, including after retry exhaustion. | `tests/test_connectors.py::test_retry_exhaustion_dead_letters_the_record` |
| 7 | Are contradictory deployment requirements rejected before design? | Yes. Intake validation rejects them with a named contradiction. | `tests/test_intake.py::test_air_gapped_with_hosted_dependency_rejected` |
| 8 | Is the deployment choice explainable and reviewable? | Yes. Ordered rules, the rule that fired and each rejected alternative are printed. | `design/solution_design.py::RULES`, `tests/test_design.py::test_changing_one_requirement_changes_the_design` |
| 9 | Is there a documented rollback procedure? | Yes. The runbook carries a rollback section for the chosen pattern. | `handoff/generate.py::## Rollback` |
| 10 | Are acceptance criteria agreed up front and checked automatically? | Yes. Accuracy, latency and PII criteria are evaluated on a golden set, and a planted regression fails them. | `poc/criteria.yaml::zero_pii`, `tests/test_poc.py::test_planted_accuracy_regression_fails` |
| 11 | Is a PII leak in an output detected? | Yes. The evaluation fails when an output contains a PII pattern. | `tests/test_poc.py::test_planted_pii_regression_fails` |
| 12 | Is the build reproducible? | Yes. The runbook, questionnaire and checklist are built twice and compared byte for byte. | `scripts/verify.sh::cmp` |
| 13 | Does the service authenticate callers? | GAP | none |
| 14 | Is there an independent penetration test report? | GAP | none |
| 15 | Is there a third-party attestation such as SOC 2 or ISO 27001? | GAP | none |
