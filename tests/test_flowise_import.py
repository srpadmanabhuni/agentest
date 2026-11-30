"""Flowise Chat Message import: hand-written usedTools import to the same verdicts as the LangGraph log."""

from __future__ import annotations

import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
FL = ROOT / "examples" / "flowise_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = FL / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS),
                 "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_flowise_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "flowise.otlp.jsonl"
    assert main(["std", "import", str(FL / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "f.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 130 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_documented_chat_message_shape():
    first = json.loads((FL / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    assert [m["role"] for m in first["trace"]] == ["userMessage", "apiMessage"]
    tools = first["trace"][1]["usedTools"]
    assert tools[0]["tool"] == "get_policy" and tools[0]["toolInput"] == {"category": "travel"}
    assert {"tool", "toolInput", "toolOutput"} <= set(tools[0])


def _ep(trace, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": trace}, json.loads(MAP.read_text()), base=FL / "import")


def test_used_tools_and_agent_reasoning_fallback():
    ep = _ep([
        {"role": "userMessage", "content": "do it", "sessionId": "s1"},
        {"role": "apiMessage", "content": "done", "usedTools": [
            {"tool": "lookup", "toolInput": {"q": "x"}, "toolOutput": "row 7"},
            {"tool": "write", "toolInput": '{"k": 1}', "toolOutput": "boom", "error": True},
        ]},
    ])
    assert [(c.name, c.arguments, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "row 7", False), ("write", {"k": 1}, "boom", True)]
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("assistant", "done")]
    assert ep.conversation == "s1"

    # message-level usedTools wins over agentReasoning (do not count twice)
    both = _ep([{"role": "apiMessage", "content": "ok", "usedTools": [
        {"tool": "lookup", "toolInput": {"q": "x"}, "toolOutput": "row 7"}],
        "agentReasoning": [{"usedTools": [{"tool": "lookup", "toolInput": {"q": "x"}, "toolOutput": "row 7"}]}]}])
    assert [c.name for c in both.tool_calls] == ["lookup"]

    fallback = _ep([{"role": "apiMessage", "content": "ok", "usedTools": [],
                     "agentReasoning": [{"usedTools": [{"tool": "lookup", "toolInput": {"q": "x"}, "toolOutput": "row 7"}]}]}])
    assert [(c.name, c.arguments, c.result) for c in fallback.tool_calls] == [("lookup", {"q": "x"}, "row 7")]


def test_metrics_export_is_not_read_as_tools():
    """Flowise OpenTelemetry is metrics-only; a metrics payload has no usedTools to map."""
    ep = _ep([{"name": "flowise_predictions_total", "value": 3}])
    assert ep.tool_calls == []
