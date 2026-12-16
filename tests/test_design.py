from design.solution_design import choose, render, sizing

PATTERNS = {"multi_tenant_saas", "single_tenant_vpc", "on_prem_air_gapped"}


def test_default_requirements_pick_single_tenant_vpc(req):
    # covers: R2
    d = choose(req)
    assert d.pattern == "single_tenant_vpc"
    assert d.rule_id == "R2"


def test_changing_one_requirement_changes_the_design(req):
    # covers: R2
    before = choose(req)
    req["data"]["sensitivity"] = "internal"
    req["compliance"] = ["audit_logging"]
    after = choose(req)
    assert (before.pattern, after.pattern) == ("single_tenant_vpc", "multi_tenant_saas")
    assert after.rule_id == "R3"
    assert render(req) != render({**req, "data": {**req["data"], "sensitivity": "confidential"}})


def test_air_gapped_wins_over_other_rules(req):
    # covers: R2
    req["deployment"]["network"] = "air_gapped"
    d = choose(req)
    assert (d.pattern, d.rule_id) == ("on_prem_air_gapped", "R1")


def test_rejected_alternatives_carry_a_reason(req):
    # covers: R2
    d = choose(req)
    assert {p for p, _ in d.rejected} == PATTERNS - {d.pattern}
    assert all(len(reason) > 10 for _, reason in d.rejected)


def test_sizing_from_volume_and_slo(req):
    # covers: R3
    req["volume"] = {"requests_per_day": 864000, "peak_multiplier": 2}
    req["slo"]["latency_p95_ms"] = 800
    s = sizing(req)
    assert s["peak_rps"] == 20.0
    assert s["concurrency"] == 16
    assert s["replicas"] == 4


def test_sizing_minimum_replicas_for_availability(req):
    # covers: R3
    assert sizing(req)["replicas"] == 2
    req["slo"]["availability_pct"] = 99.0
    assert sizing(req)["replicas"] == 1


def test_render_sections_and_determinism(req):
    # covers: R3
    md = render(req)
    for needle in ("```mermaid", "## Integration points", "## Sizing", "## Risks", "## Open questions", "## Decision"):
        assert needle in md
    assert render(req) == md
    assert "Rejected" in md


def test_identity_none_raises_an_open_question(req):
    # covers: R3
    req["identity_provider"] = "none"
    assert "identity provider" in render(req).split("## Open questions")[1].lower()
