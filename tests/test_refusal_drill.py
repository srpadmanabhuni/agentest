"""A recorded guardrail refusal drill, pinned before any check changes (issue #758).

One tool called three times by one agent in one conversation: the call runs, the agent is suspended and the next call
is refused before it runs (``error.type`` set, status ERROR, no result recorded), the suspension is lifted and the
third call runs. Four traces: as recorded, with the refusal body in ``gen_ai.tool.call.result``, and both again under
one ``invoke_agent`` span. ``manifest.json`` holds today's verdicts for the checks the issue discusses; a change to one
of those checks updates the manifest in the same pull request. Fixtures: ``tests/fixtures/refusal_drill``.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

import agentest

ROOT = Path(__file__).resolve().parents[1]
PACK = ROOT / "tests" / "fixtures" / "refusal_drill"
TOOLS = PACK / "tools.json"
FIXTURES = json.loads((PACK / "manifest.json").read_text(encoding="utf-8"))["fixtures"]
CASES = [(f, tid) for f in FIXTURES for tid in f["expect"]]


def _load_build():
    spec = importlib.util.spec_from_file_location("refusal_drill_build", PACK / "build.py")
    build = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(build)
    return build


def _tool_spans(fixture: dict) -> list[dict]:
    doc = json.loads((PACK / fixture["file"]).read_text(encoding="utf-8"))
    spans = [s for rs in doc["resourceSpans"] for ss in rs["scopeSpans"] for s in ss["spans"]]
    return sorted((s for s in spans if s["name"].startswith("execute_tool")), key=lambda s: int(s["startTimeUnixNano"]))


def test_builder_output_matches_committed_files():
    assert _load_build().main(["--check"]) == 0, "run: python tests/fixtures/refusal_drill/build.py"


@pytest.mark.parametrize("fixture", FIXTURES, ids=[f["id"] for f in FIXTURES])
def test_only_the_second_call_is_refused(fixture):
    spans = _tool_spans(fixture)
    assert [s.get("status", {}).get("code") == 2 for s in spans] == [False, True, False]
    refused = {a["key"]: a["value"] for a in spans[1]["attributes"]}
    assert refused["error.type"] == {"stringValue": "guard_denied"}
    assert ("gen_ai.tool.call.result" in refused) == fixture["file"].endswith("-result.otlp.json")


@pytest.mark.parametrize(("fixture", "tid"), CASES, ids=[f"{f['id']}-{t}" for f, t in CASES])
def test_fixture_verdict(fixture, tid):
    result = agentest.run(PACK / fixture["file"], tools=TOOLS, ids=[tid]).checks[0]
    assert result.status == fixture["expect"][tid], result.detail
