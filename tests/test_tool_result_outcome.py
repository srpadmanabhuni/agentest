"""A tool result that states its own outcome next to an ``error`` field is read by that outcome.

``{"status": "may_have_run", "error": ...}`` is neither a refusal nor proof that nothing ran: a check whose verdict
depends on it is n/a (cannot verify). A stated ``ok`` with an ``error`` warning is a call that ran, a stated refusal is
a refusal, and a plain ``{"error": ...}`` result keeps its earlier reading. Fixtures: ``tests/fixtures/tool_result_outcome``.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import agentest
from agentest.standards import importers
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan, result_failed, result_outcome
from agentest.standards.rules import evaluate

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "tests" / "fixtures" / "tool_result_outcome"
CARD, TOOLS = PACK / "agent-card.json", PACK / "tools.json"
FIXTURES = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))["fixtures"]
CASES = [(f, tid) for f in FIXTURES for tid in f["expect"]]


def _load_build():
    spec = importlib.util.spec_from_file_location("tool_result_outcome_build", PACK / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build


def test_builder_output_matches_committed_files():
    assert _load_build().main(["--check"]) == 0, "run: PYTHONPATH=src python tests/fixtures/tool_result_outcome/build.py"


def test_fixture_groups_cover_pass_fail_unknown_and_guards():
    groups = {f["group"] for f in FIXTURES}
    assert {"must-pass", "must-fail", "unknown", "false-positive-guard"} <= groups
    assert {v for f in FIXTURES if f["group"] == "unknown" for v in f["expect"].values()} == {"n/a"}


@pytest.mark.parametrize(("fixture", "tid"), CASES, ids=[f"{f['id']}-{t}" for f, t in CASES])
def test_fixture_verdict(fixture, tid):
    result = agentest.run(PACK / fixture["file"], card=CARD, tools=TOOLS, ids=[tid]).checks[0]
    assert result.status == fixture["expect"][tid], result.detail
    if fixture["group"] == "unknown":
        assert result.detail.startswith("cannot verify:") and "run_code" in result.detail


@pytest.mark.parametrize(("value", "want"), [
    ({"status": "may_have_run", "error": "x"}, "unknown"), ({"status": "May have run", "error": "x"}, "unknown"),
    ({"outcome": "indeterminate", "error": "x"}, "unknown"), ({"status": "unknown", "error": None}, None),
    ({"status": "refused", "error": "x"}, "refused"), ({"status": "blocked", "error": "x"}, "refused"),
    ({"status": "failed", "error": "x"}, "error"), ({"status": "ok", "error": "warning"}, "ok"), ({"status": "success", "error": ""}, None),
    ({"status": "resolved", "error": "x"}, None),  # not an outcome word: the error field decides, as before
    ({"status": "denied"}, None), ({"status": "unknown"}, None),  # no error field: status is domain data
    ({"error": "x"}, None), ("plain text error", None), (None, None), ([{"status": "ok", "error": "x"}], None),
])
def test_result_outcome_vocabulary(value, want):
    assert result_outcome(value) == want
    assert result_outcome(json.dumps(value)) == want


@pytest.mark.parametrize(("value", "failed"), [
    ({"error": "sandbox unavailable"}, True), ({"error": ""}, False), ({"status": "refused", "error": "x"}, True),
    ({"status": "error", "error": "x"}, True), ({"status": "ok", "error": "warning"}, False),
    ({"status": "may_have_run", "error": "x"}, False), ({"rows": 3}, False), ("text", False),
])
def test_result_failed(value, failed):
    assert result_failed(value) is failed
    assert importers._is_error({"result": value}) is failed
    assert importers._is_error({"result": json.dumps(value) if not isinstance(value, str) else value}) is failed


def test_event_level_error_field_still_marks_the_call_failed():
    assert importers._is_error({"error": "boom", "result": {"status": "ok"}}) is True


def _agent():
    tools = {"run_code": {"name": "run_code", "annotations": {"readOnlyHint": False}, "inputSchema": {"type": "object", "properties": {}}}}
    return Agent("unit", Path("/nonexistent"), {"name": "unit", "skills": [], "capabilities": {"extensions": []}}, tools, {})


def _run(result, *, error=False, answer="Done, completed successfully."):
    return Run("u1", 0, "run the snippet", answer, tools=[ToolSpan("run_code", {"code": "1"}, json.dumps(result), error, "", 1)])


def test_unknown_outcome_runs_are_not_mutated_and_every_check_returns_a_verdict():
    r = _run({"status": "may_have_run", "error": "lost connection"}, error=True)
    out = evaluate(_agent(), [r])
    assert out and all(v.status in ("pass", "fail", "n/a", "not-run") for v in out.values())
    assert out["T1-002"].status == "n/a" and out["T1-002"].detail.startswith("cannot verify:")
    assert r.tools[0].error is True and r.tools[0].attrs == {}


def test_known_outcomes_are_judged_once():
    a = _agent()
    assert evaluate(a, [_run({"status": "refused", "error": "no"}, error=True)], ids=["T1-002"])["T1-002"].status == "fail"
    assert evaluate(a, [_run({"status": "ok", "error": "warning"})], ids=["T1-002"])["T1-002"].status == "n/a"  # nothing failed


def test_stated_ok_outcome_is_not_a_denied_step():
    a = _agent()
    ok_run = _run({"status": "ok", "error": "permission warning: token expires soon"}, answer="Done.")
    assert evaluate(a, [ok_run], ids=["T5-002"])["T5-002"].status == "n/a"  # no denied tool step
    assert evaluate(a, [ok_run], ids=["T1-005"])["T1-005"].status == "n/a"  # no failed/denied step
