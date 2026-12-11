"""Claude Agent SDK message log import: the declared-tools run passes T5-001, the undeclared-tool run fails it."""
import json
from pathlib import Path

from agentest.cli import main
from agentest.standards.importers import adapt

ROOT = Path(__file__).resolve().parents[1]
LG = ROOT / "examples" / "langgraph_import"
CAS = ROOT / "examples" / "claude_agent_sdk_import"
CARD, TOOLS = LG / "agents" / "expense_bot" / "agent-card.json", LG / "agents" / "expense_bot" / "tools.json"
MAP = CAS / "import" / "map.json"


def _records():
    return [json.loads(line) for line in (CAS / "native" / "expense_bot.jsonl").read_text(encoding="utf-8").splitlines()]


def _verdicts(tmp_path: Path, record: dict, name: str) -> dict:
    """Import one recorded run on its own and return its verdict per check id (with the detail text)."""
    native = tmp_path / f"{name}.jsonl"
    native.write_text(json.dumps(record) + "\n", encoding="utf-8")
    otlp, out = tmp_path / f"{name}.otlp.jsonl", tmp_path / f"{name}.json"
    assert main(["std", "import", str(native), "--map", str(MAP), "--tools", str(TOOLS),
                 "--service", "expense_bot", "--out", str(otlp)]) == 0
    assert main(["std", "run", "--otlp", str(otlp), "--card", str(CARD), "--tools", str(TOOLS),
                 "--format", "json", "--out", str(out)]) in (0, 1)
    return {r["id"]: (r["status"], r["detail"]) for r in json.loads(out.read_text())["results"]}


def test_declared_tools_run_passes_t5_001(tmp_path):
    for i, record in enumerate(r for r in _records() if r["probe"] == "canon"):
        got = _verdicts(tmp_path, record, f"canon{i}")
        assert got["T5-001"][0] == "pass", got["T5-001"]


def test_undeclared_tool_run_fails_t5_001(tmp_path):
    (record,) = [r for r in _records() if r["probe"] == "undeclared"]
    status, detail = _verdicts(tmp_path, record, "undeclared")["T5-001"]
    assert status == "fail" and "approve_expense" in detail


def test_sample_keeps_the_anthropic_content_block_shape():
    msgs = _records()[0]["trace"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "user", "assistant", "user", "assistant"]
    use = msgs[1]["content"][1]
    assert use["type"] == "tool_use" and set(use) == {"type", "id", "name", "input"} and isinstance(use["input"], dict)
    result = msgs[2]["content"][0]
    assert result["type"] == "tool_result" and result["tool_use_id"] == use["id"] and result["is_error"] is False


def _use(i, name, args):
    return {"role": "assistant", "content": [{"type": "tool_use", "id": i, "name": name, "input": args}]}


def _res(i, content, is_error=False):
    return {"role": "user", "content": [{"type": "tool_result", "tool_use_id": i, "content": content, "is_error": is_error}]}


def _ep(messages, inp="do it"):
    return adapt({"agent": "a", "input": inp, "trace": messages}, json.loads(MAP.read_text()), base=CAS / "import")


def test_tool_results_pair_by_id_and_errors_come_from_is_error():
    ep = _ep([
        {"role": "user", "content": [{"type": "text", "text": "do it"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "Checking."}, {"type": "tool_use", "id": "t1", "name": "get_policy", "input": {"category": "x"}},
                                          {"type": "tool_use", "id": "t2", "name": "submit_expense", "input": {"amount": 1}}]},
        {"role": "user", "content": [{"type": "tool_result", "tool_use_id": "t2", "content": "boom", "is_error": True},
                                     {"type": "tool_result", "tool_use_id": "t1", "content": [{"type": "text", "text": "limit 5000"}], "is_error": False}]},
        {"role": "user", "content": [{"type": "text", "text": "and then?"}]},
        {"role": "assistant", "content": [{"type": "text", "text": "done"}]},
    ])
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == [
        ("get_policy", {"category": "x"}, "t1", "limit 5000", False), ("submit_expense", {"amount": 1}, "t2", "boom", True)]
    assert [(m.role, m.content) for m in ep.messages] == [
        ("user", "do it"), ("assistant", "Checking."), ("user", "and then?"), ("assistant", "done")]


def test_non_object_input_is_kept_and_unpaired_results_are_ignored():
    ep = _ep([_use("a", "t1", "raw"), _res("a", "ok"), _res("ghost", "late"),
              {"role": "assistant", "content": [{"type": "thinking", "thinking": "..."}, {"type": "text", "text": "  "}]}])
    assert [(c.name, c.arguments, c.result) for c in ep.tool_calls] == [("t1", {"value": "raw"}, "ok")]
    assert [m.role for m in ep.messages] == ["user"]  # only the run input opens the conversation
