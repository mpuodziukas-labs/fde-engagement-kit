"""Pick a deployment pattern from requirements by explicit, ordered rules and render SOLUTION-DESIGN.md."""
import math
import os
import sys
from collections import namedtuple

import yaml

Decision = namedtuple("Decision", "pattern rule_id rule_text rejected")

STRICT_COMPLIANCE = {"data_residency", "tenant_isolation"}

# Ordered: the first rule whose predicate is true wins.
RULES = [
    ("R1", "on_prem_air_gapped", "deployment.network is air_gapped",
     lambda r: r["deployment"]["network"] == "air_gapped"),
    ("R2", "single_tenant_vpc",
     "data.sensitivity is confidential or restricted, or compliance needs data_residency or tenant_isolation",
     lambda r: r["data"]["sensitivity"] in ("confidential", "restricted")
     or bool(STRICT_COMPLIANCE & set(r.get("compliance") or []))),
    ("R3", "multi_tenant_saas", "default when no stricter rule applies", lambda r: True),
]

BOUNDARY = {
    "multi_tenant_saas": "Shared multi-tenant service, tenant-scoped data",
    "single_tenant_vpc": "Dedicated single-tenant VPC",
    "on_prem_air_gapped": "Customer on-prem, no outbound network",
}
PER_REPLICA_CONCURRENCY = 4  # assumption, stated in the rendered document


def choose(req):
    fired = next(i for i, (_, _, _, pred) in enumerate(RULES) if pred(req))
    rid, pattern, text, _ = RULES[fired]
    rejected = []
    for i, (xid, xpat, xtext, xpred) in enumerate(RULES):
        if i == fired:
            continue
        if i < fired:
            reason = f"{xid} did not fire: it needs {xtext}"
        elif xpred(req):
            reason = f"{xid} also matches but {rid} has priority"
        else:
            reason = f"{xid} does not match: it needs {xtext}"
        rejected.append((xpat, reason))
    return Decision(pattern, rid, text, rejected)


def sizing(req):
    avg_rps = req["volume"]["requests_per_day"] / 86400
    peak_rps = avg_rps * req["volume"]["peak_multiplier"]
    concurrency = math.ceil(round(peak_rps * req["slo"]["latency_p95_ms"] / 1000, 9))
    min_replicas = 2 if req["slo"]["availability_pct"] >= 99.5 else 1
    replicas = max(min_replicas, math.ceil(concurrency / PER_REPLICA_CONCURRENCY))
    return {"avg_rps": round(avg_rps, 4), "peak_rps": round(peak_rps, 4),
            "concurrency": concurrency, "replicas": replicas, "min_replicas": min_replicas}


def _risks(req, d):
    risks = ["Model quality on real customer text is unproven until the PoC criteria pass on customer data; this kit uses a stub model."]
    if "contact_pii" in req["data"]["classes"]:
        risks.append("contact_pii is in scope: redaction recall bounds leakage and must be measured on customer samples.")
    risks.append({
        "multi_tenant_saas": "Shared infrastructure: tenant isolation rests on application-level scoping.",
        "single_tenant_vpc": "One environment per customer raises operating cost and slows upgrades.",
        "on_prem_air_gapped": "Offline model and dependency updates are manual, so patch cadence can slip.",
    }[d.pattern])
    if req["identity_provider"] == "none":
        risks.append("No identity provider is specified, so the service would be unauthenticated.")
    return risks


def _questions(req):
    qs = []
    if req["identity_provider"] == "none":
        qs.append("Which identity provider will staff authenticate against? None is specified.")
    else:
        qs.append(f"How are roles mapped from {req['identity_provider']} claims to claim visibility?")
    if "retention_7y" not in (req.get("compliance") or []):
        qs.append("What retention period applies to question and answer logs?")
    qs.append("What peak multiplier does the call center actually see? The sizing uses the stated value.")
    return qs


def _diagram(req, d):
    lines = ["flowchart LR",
             f'  subgraph boundary["{BOUNDARY[d.pattern]}"]',
             '    svc["Answer service"] --> guard["Validation and PII redaction"] --> model["Model interface"]',
             '    ing["Connectors: CSV and webhook"] --> store[("Claims store")]',
             "    svc --> store",
             "  end",
             '  src["Claims source systems"] --> ing',
             '  user["Staff client"] --> svc']
    if req["identity_provider"] != "none":
        lines += [f'  user --> idp["Identity provider: {req["identity_provider"]}"]', "  idp -.-> svc"]
    return "\n".join(lines)


def render(req):
    d, s = choose(req), sizing(req)
    out = [f"# Solution design: {req['customer']}", "",
           "Synthetic engagement. The customer is fictional and every number is invented.", "",
           f"Use case: {req['use_case']}.", "", "## Decision", "",
           f"- Pattern: `{d.pattern}`", f"- Rule that fired: {d.rule_id}, {d.rule_text}", "- Rejected alternatives:"]
    out += [f"  - `{p}`: {why}" for p, why in d.rejected]
    out += ["", "## Architecture", "", "```mermaid", _diagram(req, d), "```", "", "## Integration points", "",
            "- Claims source systems push CSV files or webhook JSON through the connectors (schema mapping, dedupe key, dead-letter file).",
            f"- Identity provider: {req['identity_provider']}.",
            "- Model interface: a narrow `complete(prompt, record)` call, so the model behind it can be swapped without touching the service.",
            "- Health: `/healthz` for liveness, `/readyz` for readiness with per-check timing.", "",
            "## Sizing", "",
            f"- Average load: {s['avg_rps']:.4f} requests per second ({req['volume']['requests_per_day']} per day).",
            f"- Peak load: {s['peak_rps']:.4f} requests per second (multiplier {req['volume']['peak_multiplier']}).",
            f"- Concurrency at p95 {req['slo']['latency_p95_ms']} ms: {s['concurrency']} (Little's law, rounded up).",
            f"- Replicas: {s['replicas']}. Assumes {PER_REPLICA_CONCURRENCY} concurrent requests per replica and a floor of "
            f"{s['min_replicas']} replica(s) for the {req['slo']['availability_pct']} percent availability target.", "",
            "## Risks", ""]
    out += [f"- {r}" for r in _risks(req, d)]
    out += ["", "## Open questions", ""]
    out += [f"- {q}" for q in _questions(req)]
    return "\n".join(out) + "\n"


def main(argv):
    out_dir = os.path.dirname(os.path.abspath(__file__))
    args = list(argv)
    if "--out" in args:
        i = args.index("--out")
        out_dir = args[i + 1]
        del args[i:i + 2]
    if len(args) != 1:
        print("usage: python3 -m design.solution_design REQUIREMENTS.yaml [--out DIR]", file=sys.stderr)
        return 1
    with open(args[0], encoding="utf-8") as f:
        req = yaml.safe_load(f)
    d = choose(req)
    print(f"pattern: {d.pattern}")
    print(f"rule fired: {d.rule_id} ({d.rule_text})")
    for p, why in d.rejected:
        print(f"rejected: {p}: {why}")
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "SOLUTION-DESIGN.md"), "w", encoding="utf-8") as f:
        f.write(render(req))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
