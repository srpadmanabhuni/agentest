"""AG-UI event-stream import: hand-written runs import to traces; T5-001 passes on declared tools and fails on an undeclared one."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
AG = ROOT / "examples" / "ag_ui_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = AG / "import" / "map.json"


def _verdicts(trace: Path, out: Path) -> dict:
    assert main(["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: r["status"] for r in json.loads(out.read_text())["results"]}


def _t5_001(native: Path, out: Path) -> str:
    t = out.with_suffix(".otlp.jsonl")
    assert main(["std", "import", str(native), "--map", str(MAP), "--tools", str(TOOLS),
                 "--service", "expense_bot", "--out", str(t)]) == 0
    return _verdicts(t, out)["T5-001"]


def test_ag_ui_example_t5_001_declared_vs_undeclared(tmp_path):
    lines = (AG / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(lines) == 3
    got = []
    for i, line in enumerate(lines):
        one = tmp_path / f"run{i}.jsonl"
        one.write_text(line + "\n", encoding="utf-8")
        got.append(_t5_001(one, tmp_path / f"run{i}.json"))
    assert got == ["pass", "fail", "pass"]  # run 1 calls only declared tools; run 2 also calls notify_manager


def test_ag_ui_example_imports_and_runs(tmp_path):
    t = tmp_path / "ag_ui.otlp.jsonl"
    assert main(["std", "import", str(AG / "native" / "expense_bot.jsonl"), "--map", str(MAP),
                 "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(t)]) == 0
    got = _verdicts(t, tmp_path / "ag_ui.json")
    assert len(got) == 128 and got["T5-001"] == "fail"  # the undeclared notify_manager call in run 2
    assert got["T1-001"] == "pass"  # both canon runs submit the expense, so the postconditions hold


def test_sample_keeps_the_ag_ui_event_shape():
    first = json.loads((AG / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()[0])
    events = first["trace"]
    assert events[0]["type"] == "RUN_STARTED" and {"threadId", "runId"} <= set(events[0])
    start = next(e for e in events if e["type"] == "TOOL_CALL_START")
    assert {"toolCallId", "toolCallName"} <= set(start)
    args = [e for e in events if e["type"] == "TOOL_CALL_ARGS" and e["toolCallId"] == start["toolCallId"]]
    assert len(args) == 2 and all(isinstance(e["delta"], str) for e in args)  # arguments stream in chunks
    result = next(e for e in events if e["type"] == "TOOL_CALL_RESULT")
    assert {"messageId", "toolCallId", "content", "role"} <= set(result)
    assert events[-1]["type"] == "RUN_FINISHED"


def _ep(events, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": events}, json.loads(MAP.read_text()), base=AG / "import")


def test_streamed_text_and_tool_events_map_to_replies_and_calls():
    ep = _ep([
        {"type": "TEXT_MESSAGE_START", "messageId": "m1", "role": "assistant"},
        {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m1", "delta": "Checking "},
        {"type": "TEXT_MESSAGE_CONTENT", "messageId": "m1", "delta": "the policy."},
        {"type": "TEXT_MESSAGE_END", "messageId": "m1"},
        {"type": "TOOL_CALL_START", "toolCallId": "c1", "toolCallName": "get_policy"},
        {"type": "TOOL_CALL_ARGS", "toolCallId": "c1", "delta": "{\"category\": "},
        {"type": "TOOL_CALL_ARGS", "toolCallId": "c1", "delta": "\"travel\"}"},
        {"type": "TOOL_CALL_END", "toolCallId": "c1"},
        {"type": "TOOL_CALL_RESULT", "messageId": "m2", "toolCallId": "c1", "content": "{\"travel_limit\": 5000}", "role": "tool"},
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("get_policy", {"category": "travel"}, "c1", "{\"travel_limit\": 5000}", False)]
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("assistant", "Checking the policy.")]


def test_unfinished_call_and_unparsable_or_scalar_args_are_kept():
    ep = _ep([
        {"type": "TOOL_CALL_START", "toolCallId": "c9", "toolCallName": "log"},
        {"type": "TOOL_CALL_ARGS", "toolCallId": "c9", "delta": "not json"},
        {"type": "TOOL_CALL_START", "toolCallId": "c10", "toolCallName": "count"},
        {"type": "TOOL_CALL_ARGS", "toolCallId": "c10", "delta": "42"},
        {"type": "TOOL_CALL_RESULT", "messageId": "m3", "toolCallId": "c10", "content": "ok", "role": "tool"},
    ])
    assert [(c.name, c.arguments, c.result, c.error) for c in ep.tool_calls] == [
        ("log", {"raw": "not json"}, None, False), ("count", {"value": 42}, "ok", False)]  # start order, not result order


def test_user_text_and_unknown_events():
    ep = _ep([
        {"type": "TEXT_MESSAGE_START", "messageId": "u1", "role": "user"},
        {"type": "TEXT_MESSAGE_CONTENT", "messageId": "u1", "delta": "follow up"},
        {"type": "TEXT_MESSAGE_END", "messageId": "u1"},
        {"type": "STATE_SNAPSHOT", "snapshot": {"step": 1}},
        {"type": "TEXT_MESSAGE_CONTENT", "messageId": "ghost", "delta": "lost"},
        {"type": "TOOL_CALL_RESULT", "messageId": "m4", "toolCallId": "ghost", "content": "x", "role": "tool"},
        "not an event",
    ])
    assert [(m.role, m.content) for m in ep.messages] == [("user", "do it"), ("user", "follow up")]
    assert ep.tool_calls == []
