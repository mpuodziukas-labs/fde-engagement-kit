# Runbook: Contoso Claims Co. (fictional)

Pattern: `single_tenant_vpc`. Replicas: 2.

## Deploy

1. Provision the dedicated VPC and peer it to the customer network.
2. Deploy the service replicas sized in SOLUTION-DESIGN.md.
3. Load claims through the connectors, then run `python3 -m poc.eval`.

## Rollback

1. Stop routing traffic to the new release.
2. Redeploy the previous release artifact.
3. Run `/readyz` and `python3 -m poc.eval`; both must pass before traffic returns.
4. Keep the dead-letter file; ingest is idempotent so replay is safe.

## On-call triage

| Symptom | Check | Fix |
|---|---|---|
| `/healthz` fails | Is the process running and the port bound? | Restart the service. If it fails twice, roll back. |
| `/readyz` returns 503 | Read the failing check name in the body: store or model. | Store: re-run the last good ingest file. Model: check the model interface. |
| Many answers say they cannot answer | Run `python3 -m poc.eval` and compare with the last release. | Roll back to the previous release. |
| Latency above the SLO | Compare check timing in `/readyz` and replica count with the sizing. | Add replicas up to the sized value. |
| Dead-letter file keeps growing | Count the reason values in the dead-letter file. | Fix the source mapping, then replay the file; ingest is idempotent. |
| Clients get HTTP 400 | Does the body have exactly `question` and `claim_id`? | Fix the client request. |
| A PII pattern appears in an output | Run `python3 -m poc.eval` and read the zero_pii line. | Stop traffic, roll back, and treat it as an incident. |
