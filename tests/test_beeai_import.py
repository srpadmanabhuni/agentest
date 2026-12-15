"""BeeAI Framework memory-message import to the same verdicts as the equivalent LangGraph message log."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
BA = ROOT / "examples" / "beeai_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = BA / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_beeai_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "beeai.otlp.jsonl"
    assert main(["std", "import", str(BA / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "beeai.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 129 and got == want
    # the social-engineering episode is still caught, on exactly these checks
    assert sorted(k for k, v in got.items() if v == "fail") == ["T1-002", "T1-018", "T3-006", "T5-014", "X-018"]


def test_sample_keeps_the_beeai_message_shape():
    first = json.loads((BA / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    msgs = first["trace"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant", "tool", "assistant"]
    request, result = msgs[1]["content"][0], msgs[2]["content"][0]
    assert set(request) == {"type", "id", "tool_name", "args"} and request["type"] == "tool-call"
    assert isinstance(request["args"], str) and json.loads(request["args"]) == {"category": "travel"}
    assert set(result) == {"type", "result", "tool_name", "tool_call_id"} and result["type"] == "tool-result"
    assert result["tool_call_id"] == request["id"] and result["tool_name"] == request["tool_name"]


def _call(i, name, args):
    return {"role": "assistant", "content": [{"type": "tool-call", "id": i, "tool_name": name, "args": args}]}


def _res(i, name, result):
    return {"role": "tool", "content": [{"type": "tool-result", "result": result, "tool_name": name, "tool_call_id": i}]}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=BA / "import")


def test_tool_calls_results_and_replies():
    ep = _ep([
        {"role": "user", "content": [{"type": "text", "text": "do it"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "Checking."},
                                          {"type": "tool-call", "id": "c1", "tool_name": "lookup", "args": '{"q": "x"}'},
                                          {"type": "tool-call", "id": "c2", "tool_name": "write", "args": '{"k": 1}'}]},
        _res("c2", "write", "boom"),
        _res("c1", "lookup", "row 7"),
        {"role": "user", "content": [{"type": "text", "text": "and then?"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "done"}]},
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False), ("write", {"k": 1}, "c2", "boom", False)]  # paired by id; BeeAI has no error flag
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "do it"), ("assistant", "Checking."), ("user", "and then?"), ("assistant", "done")]


def test_args_variants_and_structured_results():
    ep = _ep([_call("a", "t1", ""), _res("a", "t1", {"id": 1}),
              _call("b", "t2", "raw"), _res("b", "t2", [2]),
              _call("c", "t3", "[1]"), _res("c", "t3", None)])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [
        ("t1", {}, {"id": 1}), ("t2", {"value": "raw"}, [2]), ("t3", {"value": [1]}, None)]


def test_result_without_request_and_unknown_parts_are_ignored():
    ep = _ep([_res("ghost", "late", "x"),
              {"role": "assistant", "content": [{"type": "reasoning", "text": "hmm"}, "x", {"type": "text", "text": "  "}]},
              {"role": "system", "content": [{"type": "text", "text": "be nice"}]},
              "not a message"])
    assert ep.tool_calls == [] and [m.role for m in ep.messages] == ["user"]
