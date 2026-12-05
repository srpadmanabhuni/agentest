"""Dify OpenTelemetry import: hand-written documented spans import to the same verdicts as the LangGraph log."""

from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
DF = ROOT / "examples" / "dify_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = DF / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS),
                 "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_dify_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "dify.otlp.jsonl"
    assert main(["std", "import", str(DF / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "dify.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 130 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_documented_dify_span_shape():
    first = json.loads((DF / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    names = [s["name"] for s in first["trace"]]
    assert names[0] == "workflow"
    assert "start_User Input" in names and "llm_LLM" in names and "end_Output" in names
    assert "tool_get_policy" in names and "tool_submit_expense" in names
    kinds = {s["name"]: s["attributes"]["dify.span.kind"] for s in first["trace"]}
    assert kinds["workflow"] == "chain" and kinds["tool_get_policy"] == "tool" and kinds["llm_LLM"] == "llm"
    args = json.loads(next(s["attributes"]["input.value"] for s in first["trace"] if s["name"] == "tool_get_policy"))
    assert args == {"category": "travel"}


def _ep(trace, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": trace}, json.loads(MAP.read_text()), base=DF / "import")


def test_documented_and_internal_tool_attributes_and_non_tool_spans():
    ep = _ep([
        {"name": "workflow", "attributes": {"dify.span.kind": "chain", "input.value": '{"query": "do it"}'}},
        {"name": "start_User Input", "attributes": {"dify.span.kind": "chain", "input.value": '{"query": "do it"}'}},
        {"name": "tool_lookup", "attributes": {
            "dify.span.kind": "tool", "dify.node_execution_id": "n1",
            "input.value": '{"q": "x"}', "output.value": '{"text": "row 7"}'}},
        {"name": "Write row", "attributes": {
            "gen_ai.span.kind": "TOOL", "gen_ai.tool.name": "write",
            "gen_ai.tool.call.id": "c2", "gen_ai.tool.call.arguments": '{"k": 1}',
            "gen_ai.tool.call.result": "boom"}, "status": {"code": 2}},
        {"name": "llm_LLM", "attributes": {"dify.span.kind": "llm", "output.value": '{"text": "done"}'}},
        {"name": "resource-wrapped", "resourceSpans": [{"scopeSpans": [{"spans": [{
            "name": "tool_flag",
            "attributes": [{"key": "dify.span.kind", "value": {"stringValue": "tool"}},
                           {"key": "input.value", "value": {"stringValue": '{"ok": true}'}},
                           {"key": "output.value", "value": {"stringValue": '"yes"'}}]}]}]}]},
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "n1", "row 7", False),
        ("write", {"k": 1}, "c2", "boom", True),
        ("flag", {"ok": True}, "", "yes", False),
    ]


def test_service_api_run_summary_is_not_read_as_tools():
    """The Service API list of workflow logs is run-level only; it has no node spans to map."""
    ep = _ep([{"id": "w1", "status": "succeeded", "total_steps": 3, "total_tokens": 12}])
    assert ep.tool_calls == []
