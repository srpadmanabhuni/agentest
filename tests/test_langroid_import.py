"""Langroid ``agent.message_history`` imports to the same verdicts as the equivalent LangGraph message log."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
LR = ROOT / "examples" / "langroid_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = LR / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_langroid_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "langroid.otlp.jsonl"
    assert main(["std", "import", str(LR / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "langroid.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 128 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_langroid_message_shape():
    first = json.loads((LR / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    msgs = first["trace"]
    assert [m["role"] for m in msgs] == ["system", "user", "assistant", "tool", "assistant", "tool", "assistant"]
    request, result = msgs[2], msgs[3]
    assert request["content"] is None and request["tool_calls"][0]["type"] == "function"
    assert isinstance(request["tool_calls"][0]["function"]["arguments"], dict)  # already a dict, not a JSON string
    assert result["tool_call_id"] == request["tool_calls"][0]["id"] and isinstance(result["content"], str)


def _m(role, content=None, **kw):
    return {"role": role, "content": content, **kw}


def _call(i, name, args):
    return {"id": i, "type": "function", "function": {"name": name, "arguments": args}}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=LR / "import")


def test_tool_calls_results_and_replies_pair_by_id():
    ep = _ep([
        _m("system", "be careful"),
        _m("user", "do it"),
        _m("assistant", "Checking.", tool_calls=[_call("c1", "lookup", {"q": "x"}), _call("c2", "write", {"k": 1})]),
        _m("tool", "boom", tool_call_id="c2", name="write"),
        _m("tool", "row 7", tool_call_id="c1", name="lookup"),
        _m("user", "and then?"),
        _m("assistant", "done"),
    ])
    assert [(c.name, c.arguments, c.call_id, c.result) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7"), ("write", {"k": 1}, "c2", "boom")]
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "do it"), ("assistant", "Checking."), ("user", "and then?"), ("assistant", "done")]


def test_older_function_call_pairs_with_its_function_message_by_name():
    ep = _ep([_m("assistant", None, function_call={"name": "lookup", "arguments": {"q": "x"}}),
              _m("function", "row 7", name="lookup")])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [("lookup", {"q": "x"}, "row 7")]
    assert [m.role for m in ep.messages] == ["user"]  # content None is no reply


def test_scalar_arguments_kept_and_orphans_ignored():
    ep = _ep([_m("assistant", "", tool_calls=[_call("a", "t1", "raw"), _call("b", "t2", None), {"id": "c", "function": None}, "x"]),
              _m("tool", "late", tool_call_id="ghost"), "not a message"])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [("t1", {"value": "raw"}, None), ("t2", {}, None)]
