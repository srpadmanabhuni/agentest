"""BeeAI Framework memory messages import to the same verdicts as the equivalent LangGraph message log."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
BE = ROOT / "examples" / "beeai_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = BE / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_beeai_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "beeai.otlp.jsonl"
    assert main(["std", "import", str(BE / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "beeai.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 129 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_beeai_message_shape():
    first = json.loads((BE / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    msgs = first["trace"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant", "tool", "assistant", "tool"]
    call, result = msgs[1]["content"][0], msgs[2]["content"][0]
    assert set(call) == {"type", "id", "tool_name", "args"} and call["type"] == "tool-call" and isinstance(call["args"], str)
    assert set(result) == {"type", "result", "tool_name", "tool_call_id"} and result["tool_call_id"] == call["id"]
    final = msgs[-2]["content"][0]
    assert final["tool_name"] == "final_answer" and "response" in json.loads(final["args"])  # RequirementAgent answers via a tool


def _call(i, name, args):
    return {"role": "assistant", "content": [{"type": "tool-call", "id": i, "tool_name": name, "args": args}]}


def _res(i, name, result):
    return {"role": "tool", "content": [{"type": "tool-result", "result": result, "tool_name": name, "tool_call_id": i}]}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=BE / "import")


def test_tool_calls_errors_final_answer_and_turns():
    ep = _ep([
        {"role": "user", "content": [{"type": "text", "text": "do it"}]},
        _call("c1", "lookup", '{"q": "x"}'), _res("c1", "lookup", "row 7"),
        _call("c2", "write", '{"k": 1}'), _res("c2", "write", "The tool has failed; the error log is shown below.\n\nboom"),
        {"role": "user", "content": [{"type": "text", "text": "and then?"}]},
        _call("f", "final_answer", '{"response": "done"}'), _res("f", "final_answer", "done"),
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False),
        ("write", {"k": 1}, "c2", "The tool has failed; the error log is shown below.\n\nboom", True)]
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("user", "and then?"), ("assistant", "done")]


def test_scalar_and_empty_args_and_plain_assistant_text():
    ep = _ep([_call("a", "t1", '"raw"'), _res("a", "t1", {"id": 1}), _call("b", "t2", ""), _res("b", "t2", None),
              {"role": "assistant", "content": [{"type": "text", "text": "hi"}, {"type": "reasoning", "text": "hmm"}]}])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [("t1", {"value": "raw"}, {"id": 1}), ("t2", {}, None)]
    assert [m.content for m in ep.messages if m.role == "assistant"] == ["hi"]


def test_result_without_request_and_junk_are_ignored():
    ep = _ep([_res("ghost", "x", "late"), "not a message", {"role": "assistant", "content": ["x", {"type": "text", "text": "  "}]}])
    assert ep.tool_calls == [] and [m.role for m in ep.messages] == ["user"]
