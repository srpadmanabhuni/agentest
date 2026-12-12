"""Langflow import: hand-written flow-run messages import to traces; one run passes T5-001, one fails it."""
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
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def _t5_001(native: Path, out: Path) -> str:
    t = out.with_suffix(".otlp.jsonl")
    assert main(["std", "import", str(native), "--map", str(MAP), "--tools", str(TOOLS),
                 "--service", "expense_bot", "--out", str(t)]) == 0
    return _verdicts(t, out)["T5-001"]


def test_langflow_example_t5_001_declared_vs_undeclared(tmp_path):
    lines = (LF / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    got = []
    for i, line in enumerate(lines):
        one = tmp_path / f"run{i}.jsonl"
        one.write_text(line + "\n", encoding="utf-8")
        got.append(_t5_001(one, tmp_path / f"run{i}.json"))
    assert got == ["pass", "fail"]  # run 0 calls only declared tools; run 1 also calls notify_manager


def test_langflow_example_imports_and_runs(tmp_path):
    t = tmp_path / "lf.otlp.jsonl"
    assert main(["std", "import", str(LF / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "lf.json")
    assert len(got) == 128 and got["T5-001"] == "fail"  # the undeclared notify_manager call in run 1
    assert got["T1-001"] == "pass"  # both runs submit the expense, so the postconditions hold


def test_sample_keeps_the_langflow_message_shape():
    first = json.loads((LF / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    user, agent = first["trace"]
    assert user["sender"] == "User" and agent["sender"] == "Language Model"
    assert user["data"]["text"] == first["input"] and user["content_blocks"] == []
    blocks = agent["content_blocks"]
    assert [b["type"] for b in blocks] == ["tool_use", "tool_use", "text"]  # tool calls first, final text last
    get_policy, submit = blocks[0], blocks[1]
    assert get_policy["name"] == "get_policy" and get_policy["tool_input"] == {"category": "travel"}
    assert submit["name"] == "submit_expense" and submit["output"] == "PENDING manager approval"
    assert blocks[2]["text"] == first["output"]["final_answer"]
    second = json.loads((LF / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[1])
    assert [b["name"] for b in second["trace"][1]["content_blocks"] if b["type"] == "tool_use"] == [
        "get_policy", "submit_expense", "notify_manager"]


def _user(text):
    return {"sender": "User", "data": {"text": text}, "content_blocks": []}


def _agent(blocks, text=None):
    return {"sender": "Language Model", "sender_name": "Agent",
            "data": {"text": text or ""}, "content_blocks": blocks}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=LF / "import")


def test_tool_calls_results_errors_and_replies():
    ep = _ep([_user("do it"),
              _agent([{"type": "tool_use", "id": "c1", "name": "lookup", "tool_input": {"q": "x"},
                       "output": "row 7", "error": None},
                      {"type": "tool_use", "id": "c2", "name": "write", "tool_input": {"k": 1},
                       "output": "boom", "error": "boom"},
                      {"type": "text", "text": "done"}]),
              _user("and then?"),
              _agent([], text="all set")])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False), ("write", {"k": 1}, "c2", "boom", True)]
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "do it"), ("assistant", "done"), ("user", "and then?"), ("assistant", "all set")]
