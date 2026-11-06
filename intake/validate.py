"""Validate customer requirements. Exit 0 when clean, 1 with a list of errors otherwise."""
import sys

import yaml

DATA_CLASSES = {"public", "internal", "claims_records", "contact_pii", "health_info"}
SENSITIVITY = {"public", "internal", "confidential", "restricted"}
COMPLIANCE = {"audit_logging", "retention_7y", "data_residency", "tenant_isolation"}
IDENTITY = {"oidc", "saml", "none"}
NETWORK = {"public_internet", "vpc_peered", "air_gapped"}
HOSTING = {"self_hostable", "hosted_only"}


def _positive(req, section, key, errors):
    val = (req.get(section) or {}).get(key)
    if not isinstance(val, (int, float)) or isinstance(val, bool) or val <= 0:
        errors.append(f"{section}.{key} must be a positive number (got {val!r})")


def validate(req):
    errors = []
    if not isinstance(req, dict):
        return ["requirements must be a mapping"]
    for key in ("customer", "use_case"):
        if not req.get(key):
            errors.append(f"{key} is required")
    if not isinstance(req.get("slo"), dict):
        errors.append("slo section is required (latency_p95_ms and availability_pct)")
    else:
        _positive(req, "slo", "latency_p95_ms", errors)
        _positive(req, "slo", "availability_pct", errors)
    if not isinstance(req.get("volume"), dict):
        errors.append("volume section is required (requests_per_day and peak_multiplier)")
    else:
        _positive(req, "volume", "requests_per_day", errors)
        _positive(req, "volume", "peak_multiplier", errors)

    data = req.get("data") or {}
    classes = data.get("classes")
    if not classes or not isinstance(classes, list):
        errors.append("data.classes must be a non-empty list")
    else:
        for c in classes:
            if c not in DATA_CLASSES:
                errors.append(f"unknown data class {c!r}")
    if data.get("sensitivity") not in SENSITIVITY:
        errors.append(f"data.sensitivity must be one of {sorted(SENSITIVITY)}")
    for c in req.get("compliance") or []:
        if c not in COMPLIANCE:
            errors.append(f"unknown compliance need {c!r}")
    if req.get("identity_provider") not in IDENTITY:
        errors.append(f"identity_provider must be one of {sorted(IDENTITY)}")

    dep = req.get("deployment") or {}
    network = dep.get("network")
    if network not in NETWORK:
        errors.append(f"deployment.network must be one of {sorted(NETWORK)}")
    deps = dep.get("dependencies") or []
    for d in deps:
        if not isinstance(d, dict) or d.get("hosting") not in HOSTING:
            errors.append(f"dependency {d!r} needs hosting in {sorted(HOSTING)}")
    if network == "air_gapped":
        for d in deps:
            if isinstance(d, dict) and d.get("hosting") == "hosted_only":
                errors.append(f"contradiction: air_gapped network with hosted-only dependency {d.get('name')!r}")
    if network == "public_internet" and data.get("sensitivity") == "restricted":
        errors.append("contradiction: restricted data on a public_internet network")
    return errors


def main(argv):
    if len(argv) != 1:
        print("usage: python3 -m intake.validate REQUIREMENTS.yaml", file=sys.stderr)
        return 1
    try:
        with open(argv[0], encoding="utf-8") as f:
            req = yaml.safe_load(f)
    except (OSError, yaml.YAMLError) as e:
        print(f"REJECT: cannot read requirements ({type(e).__name__})")
        return 1
    errors = validate(req)
    for e in errors:
        print(f"REJECT: {e}")
    if errors:
        return 1
    print("intake OK: requirements are complete and consistent")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
