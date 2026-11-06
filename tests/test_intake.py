from intake.validate import main, validate


def test_valid_requirements_pass(req):
    assert validate(req) == []


def test_missing_slo_rejected(req):
    del req["slo"]["latency_p95_ms"]
    errs = validate(req)
    assert any("slo.latency_p95_ms" in e for e in errs)


def test_missing_slo_section_rejected(req):
    del req["slo"]
    assert any("slo" in e for e in validate(req))


def test_nonpositive_slo_rejected(req):
    req["slo"]["availability_pct"] = 0
    assert any("slo.availability_pct" in e for e in validate(req))


def test_unknown_data_class_rejected(req):
    req["data"]["classes"].append("mystery_data")
    errs = validate(req)
    assert any("unknown data class" in e and "mystery_data" in e for e in errs)


def test_air_gapped_with_hosted_dependency_rejected(req):
    req["deployment"]["network"] = "air_gapped"
    req["deployment"]["dependencies"][0]["hosting"] = "hosted_only"
    assert any("contradict" in e for e in validate(req))


def test_air_gapped_with_self_hostable_is_fine(req):
    req["deployment"]["network"] = "air_gapped"
    assert validate(req) == []


def test_restricted_data_on_public_internet_rejected(req):
    req["data"]["sensitivity"] = "restricted"
    req["deployment"]["network"] = "public_internet"
    assert any("contradict" in e for e in validate(req))


def test_cli_exit_codes(tmp_path, req, capsys):
    import yaml

    good = tmp_path / "good.yaml"
    good.write_text(yaml.safe_dump(req))
    assert main([str(good)]) == 0
    del req["slo"]
    bad = tmp_path / "bad.yaml"
    bad.write_text(yaml.safe_dump(req))
    assert main([str(bad)]) == 1
    assert main([str(tmp_path / "absent.yaml")]) == 1
