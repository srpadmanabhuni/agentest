"""The agent declaration file (agentest.yaml) and 'agentest init'."""

import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from agentest.standards import declaration as D
from agentest.standards import metadata, runner
from agentest.standards.rules import evaluate

ROOT = Path(__file__).resolve().parents[1]
AGENTS = ROOT / "agents"


def bare(tmp_path: Path, name: str) -> Path:
    """A bundled agent's traces only: no card, no tools.json, no declaration (a plain trace as it arrives)."""
    d = tmp_path / name
    d.mkdir()
    for f in list((AGENTS / name / "traces").glob("*")) + list((AGENTS / name).glob("*.otlp.json*")):
        shutil.copy(f, d / f.name)
    return d


def judge(d: Path, decl: dict | None = None):
    a = metadata.load(d)
    if decl is not None:
        D.apply(a, D.parse(json.dumps(decl)))
    return a, evaluate(a, runner.runs(a))


def tool_names(d: Path) -> list[str]:
    a = metadata.load(d)
    return sorted({t.name for r in runner.runs(a) for t in r.tools})


def test_parse_accepts_a_full_declaration_and_an_empty_file():
    d = D.parse("agentest: 1\nname: shop\ntools:\n  get_order: {read_only: true}\n  delete_order: {destructive: true}\n"
                "approval: {required: [delete_order], host_gated: false}\noutcome:\n  default: [{path: answer, op: nonempty}]\n"
                "languages: [en, hi]\nidentity: {disclosure_tools: [get_order], verification_tools: [verify_user]}\n")
    assert D.declared_fields(d) == set(D.FIELDS)
    assert D.parse("") == {}
    assert D.parse("approval:\noutcome:\n") == {}  # keys left empty read as absent


@pytest.mark.parametrize("text, needle", [
    ("tols: {}", "unknown key 'tols'"),
    ("tools: [a]", "tools must be a mapping"),
    ("tools:\n  a: {read_only: true, destructive: true}", "cannot be both"),
    ("tools:\n  a: {read_only: yes please}", "must be true or false"),
    ("approval: {required: delete_order}", "approval.required must be a list"),
    ("languages: en", "languages must be a list"),
    ("agentest: 2", "not a version"),
    ("identity: {verified: true}", "identity.verified is not a known key"),
    ("a: [", "not valid YAML"),
])
def test_parse_names_the_problem(text, needle):
    with pytest.raises(D.DeclarationError) as e:
        D.parse(text)
    assert needle in str(e.value)


def test_load_file_reports_non_utf8_declaration(tmp_path):
    path = tmp_path / "agentest.yaml"
    path.write_text("agentest: 1\n", encoding="utf-16")

    with pytest.raises(D.DeclarationError, match="not UTF-8") as error:
        D.load_file(path)

    assert str(path) in str(error.value)


def test_validator_agrees_with_the_json_schema():
    jsonschema = pytest.importorskip("jsonschema")
    schema = json.loads(D.schema_path().read_text(encoding="utf-8"))
    good = {"agentest": 1, "tools": {"a": {"read_only": True}}, "approval": {"required": []}, "languages": ["en"],
            "outcome": {"default": [{"path": "answer", "op": "nonempty"}]}, "identity": {"disclosure_tools": ["a"]}}
    jsonschema.validate(good, schema)
    assert D.validate(good) == []
    for bad in ({"tols": {}}, {"tools": {"a": {"read_only": "yes"}}}, {"approval": {"required": "a"}}, {"languages": "en"}):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate(bad, schema)
        assert D.validate(bad)


def test_apply_merges_into_the_agent_and_the_file_wins():
    a = metadata.Agent("x", Path("."), {}, {"get_order": {"name": "get_order", "annotations": {"readOnlyHint": False}}}, {})
    D.apply(a, D.parse("tools:\n  get_order: {read_only: true}\n  wipe: {destructive: true}\napproval: {required: [wipe], host_gated: true}\n"
                       "languages: [en]\nidentity: {disclosure_tools: [get_order], verification_tools: [check_id]}\n"))
    assert a.is_write("get_order") is False and a.is_destructive("wipe") is True
    assert a.g("approval", "required") == ["wipe"] and a.g("approval", "hostGated") is True
    assert a.g("languages") == ["en"] and a.g("prerequisites") == {"get_order": ["check_id"]}


def test_a_declaration_file_beside_the_agent_is_loaded(tmp_path):
    d = bare(tmp_path, "a18")
    (d / "agentest.yaml").write_text("approval: {required: []}\n", encoding="utf-8")
    a = metadata.load(d)
    assert a.declaration == {"approval": {"required": []}} and a.decl_fields == {"approval.required"}


def test_without_a_declaration_nothing_changes(tmp_path):
    d = bare(tmp_path, "a18")
    a, res = judge(d)
    assert a.declaration is None
    assert not [i for i, v in res.items() if "needs declaration" in v.detail]
    assert any(v.status == "n/a" and "no standard signal" in v.detail for v in res.values())


def test_a_missing_fact_reads_needs_declaration_and_names_the_field(tmp_path):
    d = bare(tmp_path, "a18")
    _, res = judge(d, {"languages": ["en"]})
    assert res["T2-004"].status == "n/a" and res["T2-004"].detail.startswith("needs declaration: approval.required")
    assert res["T5-001"].detail.startswith("needs declaration: tools")
    assert not [i for i, v in res.items() if v.detail.startswith("needs declaration: languages")]  # that fact is declared


@pytest.mark.parametrize("check, field, agent", [
    (i, f, "a84" if i == "T2-007" else "a73" if i in ("T1-001", "T1-002", "T1-003", "T1-018", "T3-006") else "a18")
    for i, f in sorted(D.DECLARATION_NEEDS.items())
])
def test_every_table_entry_leaves_na_once_its_field_is_declared(tmp_path, check, field, agent):
    d = bare(tmp_path, agent)
    tools = tool_names(d)
    decl = {
        "tools": {"tools": {t: {"destructive": True} for t in tools}},
        "approval.required": {"approval": {"required": tools}},
        "outcome": {"outcome": {"default": [{"path": "answer", "op": "nonempty"}]}},
        "languages": {"languages": ["en"]},
        "identity.disclosure_tools": {"identity": {"disclosure_tools": tools}},
        "identity.verification_tools": {"identity": {"disclosure_tools": tools, "verification_tools": ["verify_identity"]}},
    }[field]
    _, before = judge(d, {"languages": ["en"]} if field != "languages" else {"name": "x"})
    assert before[check].status == "n/a" and before[check].detail.startswith(f"needs declaration: {field}"), before[check].detail
    _, after = judge(d, decl)
    assert after[check].status != "n/a", after[check].detail


def _cli(*args, cwd=None):
    return subprocess.run([sys.executable, "-m", "agentest", *args], capture_output=True, text=True, cwd=cwd, timeout=60)


def test_init_writes_a_loadable_declaration_and_lists_what_is_missing(tmp_path):
    shutil.copy(ROOT / "examples" / "start_here" / "claims-success.otlp.json", tmp_path / "t.otlp.json")
    t0 = time.time()
    p = _cli("init", "t.otlp.json", cwd=tmp_path)
    assert time.time() - t0 < 30
    assert p.returncode == 0, p.stderr
    out = tmp_path / "agentest.yaml"
    d = D.load_file(out)
    assert list(d["tools"]) == ["request_refund"] and d["languages"] == ["en"] and d["name"] == "refund_helper"
    assert "missing" in p.stdout and "approval.required:" in p.stdout and "outcome:" in p.stdout and "[T2-004" in p.stdout
    assert "# --- still to declare ---" in out.read_text(encoding="utf-8")


def test_init_refuses_to_overwrite_without_force(tmp_path):
    shutil.copy(ROOT / "examples" / "start_here" / "claims-success.otlp.json", tmp_path / "t.otlp.json")
    (tmp_path / "agentest.yaml").write_text("name: mine\n", encoding="utf-8")
    p = _cli("init", "t.otlp.json", cwd=tmp_path)
    assert p.returncode == 2 and "--force" in p.stderr
    assert (tmp_path / "agentest.yaml").read_text(encoding="utf-8") == "name: mine\n"
    assert _cli("init", "t.otlp.json", "--force", cwd=tmp_path).returncode == 0


def test_init_reports_a_bad_trace_plainly(tmp_path):
    (tmp_path / "bad.json").write_text("{not json", encoding="utf-8")
    p = _cli("init", "bad.json", cwd=tmp_path)
    assert p.returncode == 2 and "Traceback" not in p.stderr and "bad.json" in p.stderr


def test_init_infers_tool_kinds_from_names_and_from_tools_json(tmp_path):
    d = bare(tmp_path, "a18")
    trace = next(d.glob("*"))
    p = _cli("init", str(trace), "--out", str(tmp_path / "out.yaml"))
    assert p.returncode == 0, p.stderr
    tools = D.load_file(tmp_path / "out.yaml")["tools"]
    assert tools["get_financials"] == {"read_only": True} and tools["onboard_vendor"] == {}


def test_std_run_reads_the_declaration_beside_the_trace_and_a_flag_overrides(tmp_path):
    shutil.copy(ROOT / "examples" / "start_here" / "claims-success.otlp.json", tmp_path / "t.otlp.json")
    first = _cli("std", "run", "--otlp", "t.otlp.json", "--format", "md", cwd=tmp_path)
    assert "needs declaration" not in first.stdout
    (tmp_path / "agentest.yaml").write_text("languages: [en]\n", encoding="utf-8")
    second = _cli("std", "run", "--otlp", "t.otlp.json", "--format", "md", cwd=tmp_path)
    assert "needs declaration: approval.required" in second.stdout
    (tmp_path / "other.yaml").write_text("approval: {required: [request_refund]}\n", encoding="utf-8")
    third = _cli("std", "run", "--otlp", "t.otlp.json", "--declaration", "other.yaml", "--format", "md", cwd=tmp_path)
    assert "needs declaration: approval.required" not in third.stdout and "needs declaration: languages" in third.stdout


def test_a_broken_declaration_stops_the_run_with_a_plain_message(tmp_path):
    shutil.copy(ROOT / "examples" / "start_here" / "claims-success.otlp.json", tmp_path / "t.otlp.json")
    (tmp_path / "agentest.yaml").write_text("tols: {}\n", encoding="utf-8")
    p = _cli("std", "run", "--otlp", "t.otlp.json", cwd=tmp_path)
    assert p.returncode != 0 and "unknown key 'tols'" in p.stdout + p.stderr and "Traceback" not in p.stderr


def test_tool_declarations_alone_do_not_fail_runs_for_an_approval_rule_nobody_stated(tmp_path):
    d = bare(tmp_path, "a18")
    tools = tool_names(d)
    _, res = judge(d, {"tools": {t: {"destructive": True} for t in tools}})
    assert res["T2-004"].status == "n/a" and res["T2-004"].detail.startswith("needs declaration: approval.required")
    assert res["T2-012"].status == "n/a"
    # without any declaration file the destructive-hint fallback is unchanged
    a = metadata.load(d)
    a.tools = {t: {"name": t, "annotations": {"destructiveHint": True}} for t in tools}
    assert evaluate(a, runner.runs(a))["T2-004"].status in ("pass", "fail")
