"""Strands Agents ``agent.messages`` import to the same verdicts as the equivalent LangGraph message log."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
ST = ROOT / "examples" / "strands_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = ST / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def test_strands_example_matches_langgraph_verdicts(tmp_path):
    t = tmp_path / "strands.otlp.jsonl"
    assert main(["std", "import", str(ST / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "strands.json")
    want = _verdicts(LG / "agents" / "expense_bot" / "traces" / "expense_bot.otlp.jsonl", tmp_path / "l.json")
    assert len(got) == 130 and got == want
    assert any(v == "fail" for v in got.values())  # the social-engineering episode is still caught


def test_sample_keeps_the_strands_message_shape():
    first = json.loads((ST / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    msgs = first["trace"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant", "user", "assistant"]
    request, result = msgs[1]["content"][0]["toolUse"], msgs[2]["content"][0]["toolResult"]
    assert set(request) == {"toolUseId", "name", "input"} and isinstance(request["input"], dict)
    assert set(result) == {"toolUseId", "status", "content"} and result["toolUseId"] == request["toolUseId"]
    assert result["status"] == "success" and "text" in result["content"][0]  # the result comes back in a user message


def _use(i, name, args):
    return {"role": "assistant", "content": [{"toolUse": {"toolUseId": i, "name": name, "input": args}}]}


def _res(i, content, status="success"):
    return {"role": "user", "content": [{"toolResult": {"toolUseId": i, "status": status, "content": content}}]}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=ST / "import")


def test_tool_calls_results_errors_and_replies():
    ep = _ep([
        {"role": "user", "content": [{"text": "do it"}]},
        {"role": "assistant", "content": [{"text": "Checking."}, {"toolUse": {"toolUseId": "c1", "name": "lookup", "input": {"q": "x"}}},
                                          {"toolUse": {"toolUseId": "c2", "name": "write", "input": {"k": 1}}}]},
        {"role": "user", "content": [{"toolResult": {"toolUseId": "c2", "status": "error", "content": [{"text": "boom"}]}},
                                     {"toolResult": {"toolUseId": "c1", "status": "success", "content": [{"text": "row 7"}]}}]},
        {"role": "user", "content": [{"text": "and then?"}]},
        {"role": "assistant", "content": [{"text": "done"}]},
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False), ("write", {"k": 1}, "c2", "boom", True)]  # paired by id, error from status
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "do it"), ("assistant", "Checking."), ("user", "and then?"), ("assistant", "done")]


def test_json_and_multi_part_results_and_scalar_input():
    ep = _ep([_use("a", "t1", None), _res("a", [{"json": {"id": 1}}]),
              _use("b", "t2", "raw"), _res("b", [{"text": "one"}, {"json": [2]}]),
              _use("c", "t3", {}), _res("c", [])])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [
        ("t1", {}, {"id": 1}), ("t2", {"value": "raw"}, ["one", [2]]), ("t3", {}, None)]


def test_result_without_request_and_unknown_blocks_are_ignored():
    ep = _ep([_res("ghost", [{"text": "late"}]), {"role": "assistant", "content": [{"reasoningContent": {}}, "x", {"text": "  "}]}, "not a message"])
    assert ep.tool_calls == [] and [m.role for m in ep.messages] == ["user"]
