"""Langflow TraceRead import: hand-written Download JSON imports to the same verdicts as the LangGraph log."""

from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
LF = ROOT / "examples" / "langflow_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = LF / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS),
                 "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_langflow_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "langflow.otlp.jsonl"
    assert main(["std", "import", str(LF / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "f.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 130 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_documented_traceread_shape():
    first = json.loads((LF / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    tr = first["trace"][0]
    assert {"id", "name", "status", "flowId", "sessionId", "spans", "input", "output"} <= set(tr)
    agent = tr["spans"][0]
    assert agent["type"] == "agent" and agent["children"]
    tools = [s for s in agent["children"] if s["type"] == "tool"]
    assert tools[0]["name"] == "tool get_policy" and tools[0]["inputs"] == {"category": "travel"}
    assert {"name", "type", "inputs", "outputs", "status", "children"} <= set(tools[0])


def _ep(trace, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": trace}, json.loads(MAP.read_text()), base=LF / "import")


def test_nested_tool_spans_and_non_tool_types():
    ep = _ep([{
        "sessionId": "s1",
        "output": {"text": "done"},
        "spans": [{
            "name": "agent expense_bot", "type": "agent",
            "inputs": {"q": "do it"}, "outputs": {"text": "done"},
            "children": [
                {"name": "tool lookup", "type": "tool", "id": "c1",
                 "inputs": {"q": "x"}, "outputs": {"result": "row 7"}, "status": "ok", "children": []},
                {"name": "write", "type": "tool", "id": "c2",
                 "inputs": {"k": 1}, "outputs": "boom", "status": "error", "error": "failed", "children": []},
                {"name": "llm example-model", "type": "llm",
                 "inputs": {}, "outputs": {"text": "done"}, "status": "ok", "children": []},
                {"name": "retriever docs", "type": "retriever",
                 "inputs": {"query": "x"}, "outputs": {"documents": []}, "status": "ok", "children": []},
            ],
        }],
    }])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False), ("write", {"k": 1}, "c2", "boom", True)]
    assert ep.conversation == "s1"
    assert ("assistant", "done") in [(m.role, m.content) for m in ep.messages]


def test_otlp_health_export_is_not_read_as_tools():
    """Langflow's OTLP export is service-health only; a flow.execute span has no tool payloads."""
    ep = _ep([{"name": "flow.execute", "attributes": {"service.name": "langflow"}}])
    assert ep.tool_calls == []
