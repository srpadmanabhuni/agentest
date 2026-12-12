"""Coze import: hand-written Chat API v3 messages import to traces; one run passes T5-001, one fails it."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
CZ = ROOT / "examples" / "coze_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = CZ / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def _t5_001(native: Path, out: Path) -> str:
    t = out.with_suffix(".otlp.jsonl")
    assert main(["std", "import", str(native), "--map", str(MAP), "--tools", str(TOOLS),
                 "--service", "expense_bot", "--out", str(t)]) == 0
    return _verdicts(t, out)["T5-001"]


def test_coze_example_t5_001_declared_vs_undeclared(tmp_path):
    lines = (CZ / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2
    got = []
    for i, line in enumerate(lines):
        one = tmp_path / f"run{i}.jsonl"
        one.write_text(line + "\n", encoding="utf-8")
        got.append(_t5_001(one, tmp_path / f"run{i}.json"))
    assert got == ["pass", "fail"]  # run 0 calls only declared tools; run 1 also calls notify_manager


def test_coze_example_imports_and_runs(tmp_path):
    t = tmp_path / "coze.otlp.jsonl"
    assert main(["std", "import", str(CZ / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "coze.json")
    assert len(got) == 128 and got["T5-001"] == "fail"  # the undeclared notify_manager call in run 1
    assert got["T1-001"] == "pass"  # both runs submit the expense, so the postconditions hold


def test_sample_keeps_the_coze_message_shape():
    lines = (CZ / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()
    first = json.loads(lines[0])
    msgs = first["trace"]
    assert [m["type"] for m in msgs] == [
        "question", "function_call", "tool_response", "function_call", "tool_response", "answer"
    ]
    assert msgs[0]["role"] == "user" and msgs[0]["content"] == first["input"]
    for m in msgs:
        assert {"id", "conversation_id", "bot_id", "chat_id", "role", "type", "content", "content_type"} <= set(m)
        assert m["content_type"] == "text"
    fc1 = json.loads(msgs[1]["content"])
    assert fc1["name"] == "get_policy" and json.loads(fc1["arguments"]) == {"category": "travel"}
    fc2 = json.loads(msgs[3]["content"])
    assert fc2["name"] == "submit_expense"
    assert msgs[4]["content"] == "PENDING manager approval"
    assert msgs[5]["content"] == first["output"]["final_answer"]

    second = json.loads(lines[1])
    called = [json.loads(m["content"])["name"] for m in second["trace"] if m["type"] == "function_call"]
    assert called == ["get_policy", "submit_expense", "notify_manager"]


def _msg(role: str, msg_type: str, content: str, **extra) -> dict:
    return {"id": "m-1", "conversation_id": "conv-1", "bot_id": "bot-1", "chat_id": "chat-1",
            "role": role, "type": msg_type, "content": content, "content_type": "text", **extra}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=CZ / "import")


def test_tool_calls_results_errors_and_replies():
    ep = _ep([
        _msg("user", "question", "do it"),
        _msg("assistant", "function_call", json.dumps({"name": "lookup", "arguments": '{"q": "x"}'}), id="c1"),
        _msg("tool", "tool_response", "row 7"),
        _msg("assistant", "function_call", json.dumps({"name": "write", "arguments": {"k": 1}}), id="c2"),
        _msg("assistant", "tool_output", "boom", is_error=True),
        _msg("assistant", "answer", "done"),
        _msg("assistant", "follow_up", "Would you like anything else?"),
        _msg("user", "question", "and then?"),
        _msg("assistant", "answer", "all set"),
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("lookup", {"q": "x"}, "c1", "row 7", False), ("write", {"k": 1}, "c2", "boom", True)]
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "do it"), ("assistant", "done"), ("user", "and then?"), ("assistant", "all set")]


def test_orphan_tool_response_and_non_dict_entries_are_ignored():
    ep = _ep([
        "not a dict",
        _msg("assistant", "tool_response", "orphan"),
        _msg("assistant", "verbose", '{"msg_type": "generate_answer_finish"}'),
        _msg("assistant", "function_call", "not json"),
        _msg("assistant", "answer", "   "),
    ])
    assert ep.tool_calls == []
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it")]
