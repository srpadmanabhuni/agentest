"""CLI coverage profiles: list, run, invalid names, and SARIF."""

import json
from pathlib import Path

import jsonschema
import pytest

from agentest.cli import main
from agentest.standards.catalog import DEFAULT_IDS, catalogue
from agentest.standards.coverage_profiles import canonical_names, mapped_ids

PROFILES = canonical_names()


def _json_run(capsys, *extra):
    args = ["std", "run", "--agent", "eager", "--format", "json", *extra]
    code = main(args)
    out = capsys.readouterr()
    return code, out


@pytest.mark.parametrize("profile", PROFILES)
def test_each_profile_selects_mapped_default_ids(profile, capsys):
    code, out = _json_run(capsys, "--profile", profile)
    assert code == 0, out.err
    doc = json.loads(out.out)
    got = [r["id"] for r in doc["results"]]
    assert set(got) == set(mapped_ids(profile))
    assert len(got) == len(mapped_ids(profile))
    assert doc["selection"]["applied"] is True
    assert doc["selection"]["profile"] == profile
    assert set(got) <= set(DEFAULT_IDS)


def test_default_run_is_unchanged_without_profile(capsys):
    code, out = _json_run(capsys)
    assert code == 0
    doc = json.loads(out.out)
    assert set(r["id"] for r in doc["results"]) == set(DEFAULT_IDS)
    assert "profile" not in doc["selection"]
    assert doc["selection"]["ids"] is None
    assert doc["selection"]["pack"] is None


def test_profile_and_ids_intersect(capsys):
    code, out = _json_run(capsys, "--profile", "owasp", "--ids", "T5,X-001")
    assert code == 0, out.err
    doc = json.loads(out.out)
    got = {r["id"] for r in doc["results"]}
    mapped = set(mapped_ids("owasp", default_only=False))
    assert got
    assert got <= mapped
    assert all(i.startswith("T5-") or i == "X-001" for i in got)
    assert "X-001" not in got  # X-001 has no OWASP mapping


@pytest.mark.parametrize("bad", ["eu-ai-act", "gdpr", "not-a-standard", "owasp,nist"])
def test_invalid_profile_exits_two_and_lists_available(bad, capsys):
    assert main(["std", "run", "--agent", "eager", "--profile", bad]) == 2
    text = capsys.readouterr().out
    assert f"unknown profile {bad!r}" in text
    assert "agentest list --profiles" in text
    for name in PROFILES:
        assert name in text


def test_list_profiles_prints_canonical_names_without_counts(capsys):
    assert main(["list", "--profiles"]) == 0
    out = capsys.readouterr().out
    names = [line.split()[0] for line in out.splitlines() if line.strip()]
    assert names == PROFILES
    assert "test(s)" not in out
    assert "eu-ai-act" not in out


def test_list_profiles_json(capsys):
    assert main(["list", "--profiles", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert [r["name"] for r in rows] == PROFILES
    assert all(r["families"] and r["title"] for r in rows)


def test_list_profile_filters_catalogue_rows(capsys):
    assert main(["list", "--profile", "mitre-atlas", "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    want = {i for i in mapped_ids("mitre-atlas", default_only=False) if i in catalogue()}
    got = {r["id"] for r in rows}
    assert got == want
    assert got
    assert got < set(catalogue())


def test_list_unknown_profile_exits_two(capsys):
    assert main(["list", "--profile", "eu-ai-act"]) == 2
    err = capsys.readouterr().err
    assert "unknown profile 'eu-ai-act'" in err
    assert "owasp" in err


@pytest.mark.parametrize("profile", ["owasp", "nist", "iso-42001", "mitre-atlas"])
def test_sarif_with_profile_validates_and_records_the_map(profile, capsys, tmp_path):
    out = tmp_path / f"{profile}.sarif"
    code = main(["std", "run", "--agent", "eager", "--profile", profile, "--format", "sarif", "--out", str(out)])
    assert code == 0
    capsys.readouterr()
    doc = json.loads(out.read_text())
    schema = json.loads((Path(__file__).resolve().parents[1] / "schemas" / "sarif-2.1.0.json").read_text())
    jsonschema.Draft7Validator(schema).validate(doc)
    run = doc["runs"][0]
    assert run["properties"]["profile"] == profile
    rule_ids = [r["id"] for r in run["tool"]["driver"]["rules"]]
    assert rule_ids == sorted(mapped_ids(profile))
    for rule in run["tool"]["driver"]["rules"]:
        standards = rule.get("properties", {}).get("standards") or {}
        if standards:
            assert set(standards) <= set(run["properties"]["standards"])
    for result in run["results"]:
        assert result["ruleId"] in set(mapped_ids(profile))


def test_profile_and_pack_keep_pack_checks(capsys):
    code, out = _json_run(capsys, "--profile", "owasp", "--pack", "ma")
    assert code == 0, out.err
    doc = json.loads(out.out)
    got = {r["id"] for r in doc["results"]}
    assert set(mapped_ids("owasp")) <= got
    assert any(i.startswith("MA-") for i in got)
    assert doc["selection"]["profile"] == "owasp"
    assert doc["selection"]["pack"] == "ma"


def test_profile_works_with_md_html_and_json_formats(capsys, tmp_path):
    for fmt, suffix in (("md", "md"), ("html", "html"), ("json", "json")):
        dest = tmp_path / f"report.{suffix}"
        assert main(["std", "run", "--agent", "eager", "--profile", "owasp", "--format", fmt, "--out", str(dest)]) == 0
        capsys.readouterr()
        text = dest.read_text()
        assert text
        if fmt == "json":
            doc = json.loads(text)
            assert doc["selection"]["profile"] == "owasp"
