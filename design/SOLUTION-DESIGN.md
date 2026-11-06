# Solution design: Contoso Claims Co. (fictional)

Synthetic engagement. The customer is fictional and every number is invented.

Use case: claims status question answering for adjusters and call-center staff.

## Decision

- Pattern: `single_tenant_vpc`
- Rule that fired: R2, data.sensitivity is confidential or restricted, or compliance needs data_residency or tenant_isolation
- Rejected alternatives:
  - `on_prem_air_gapped`: R1 did not fire: it needs deployment.network is air_gapped
  - `multi_tenant_saas`: R3 also matches but R2 has priority

## Architecture

```mermaid
flowchart LR
  subgraph boundary["Dedicated single-tenant VPC"]
    svc["Answer service"] --> guard["Validation and PII redaction"] --> model["Model interface"]
    ing["Connectors: CSV and webhook"] --> store[("Claims store")]
    svc --> store
  end
  src["Claims source systems"] --> ing
  user["Staff client"] --> svc
  user --> idp["Identity provider: oidc"]
  idp -.-> svc
```

## Integration points

- Claims source systems push CSV files or webhook JSON through the connectors (schema mapping, dedupe key, dead-letter file).
- Identity provider: oidc.
- Model interface: a narrow `complete(prompt, record)` call, so the model behind it can be swapped without touching the service.
- Health: `/healthz` for liveness, `/readyz` for readiness with per-check timing.

## Sizing

- Average load: 0.1389 requests per second (12000 per day).
- Peak load: 0.5556 requests per second (multiplier 4).
- Concurrency at p95 800 ms: 1 (Little's law, rounded up).
- Replicas: 2. Assumes 4 concurrent requests per replica and a floor of 2 replica(s) for the 99.5 percent availability target.

## Risks

- Model quality on real customer text is unproven until the PoC criteria pass on customer data; this kit uses a stub model.
- contact_pii is in scope: redaction recall bounds leakage and must be measured on customer samples.
- One environment per customer raises operating cost and slows upgrades.

## Open questions

- How are roles mapped from oidc claims to claim visibility?
- What peak multiplier does the call center actually see? The sizing uses the stated value.
