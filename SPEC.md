# SPEC

What the repo shows and the command that checks it. The customer and all data are fictional.

| Claim | Check |
| --- | --- |
| Intake, design, connectors, service, poc and handoff code behave as the tests state | `make test` |
| Planted single-line bugs in ingest, redaction, validation and the interval code each fail the tests | `make mutants` |
| Golden set, solution design and handoff documents are rebuilt from code with no diff | `make regen && git status --porcelain` |
| Requirements validate, builds are byte-identical, the service smoke test and the leak check pass | `bash scripts/verify.sh` |
| Four planted defects are caught and the control stays clean | `bash scripts/verify.sh --selftest` |
