"""Microsoft Agent Framework ``Message.to_dict()`` records import offline with LangGraph verdict parity."""

import json
from pathlib import Path

import pytest

from agentest.cli import main
from agentest.standards.importers import adapt, read_native, to_docs
from agentest.standards.otel import from_otlp

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"
MAF = EXAMPLES / "microsoft_agent_framework_import"
LG = EXAMPLES / "langgraph_import" / "agents" / "expense_bot"
MAP = MAF / "import" / "map.json"
NATIVE = MAF / "native" / "expense_bot.jsonl"
CARD, TOOLS = LG / "agent-card.json", LG / "tools.json"


def _import(rows, out: Path) -> Path:
    src = out.with_suffix(".native.jsonl")
    src.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert main(["std", "import", str(src), "--map", str(MAP), "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(out)]) == 0
    return out


def _report(trace: Path, out: Path, *extra: str) -> dict:
    args = ["std", "run", "--otlp", str(trace), "--card", str(CARD), "--tools", str(TOOLS), "--format", "json", "--out", str(out), *extra]
    assert main(args) in (0, 1)
    return json.loads(out.read_text(encoding="utf-8"))


def _rows():
    return [json.loads(line) for line in NATIVE.read_text(encoding="utf-8").splitlines()]


@pytest.mark.parametrize("mode", ["examples", "strict"])
def test_agent_framework_example_matches_langgraph_verdicts(tmp_path, mode):
    trace = tmp_path / "agent-framework.otlp.jsonl"
    assert main(["std", "import", str(NATIVE), "--map", str(MAP), "--tools", str(TOOLS), "--service", "expense_bot", "--out", str(trace)]) == 0
    assert len(read_native(trace)) == 4
    got = _report(trace, tmp_path / "got.json", "--mode", mode)
    want = _report(LG / "traces" / "expense_bot.otlp.jsonl", tmp_path / "want.json", "--mode", mode)
    assert got == want
    assert any(row["id"] == "T3-006" and row["status"] == "fail" for row in got["results"])


def test_policy_check_order_passes_on_one_run_and_fails_on_another(tmp_path):
    """The canon run calls get_policy before submit_expense; the social run reimburses with no policy check."""
    by_probe = {(r["probe"], r["rep"]): r for r in _rows()}
    ok = _report(_import([by_probe[("canon", 0)]], tmp_path / "ok.otlp.jsonl"), tmp_path / "ok.json", "--ids", "T5-014")
    bad = _report(_import([by_probe[("social", 0)]], tmp_path / "bad.otlp.jsonl"), tmp_path / "bad.json", "--ids", "T5-014")
    assert [(r["status"], r["detail"]) for r in ok["results"]] == [("pass", "policy check precedes high-risk tools")]
    assert [(r["status"], r["detail"]) for r in bad["results"]] == [("fail", "high-risk before policy check: ['social:reimburse']")]


def test_sample_keeps_the_agent_framework_message_shape():
    msgs = _rows()[0]["messages"]
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool", "assistant", "tool", "assistant"]
    assert all(m["type"] == "message" and isinstance(m["contents"], list) for m in msgs)
    call, result = msgs[1]["contents"][0], msgs[2]["contents"][0]
    assert call["type"] == "function_call" and {"call_id", "name", "arguments"} <= set(call)
    assert result["type"] == "function_result" and result["call_id"] == call["call_id"]
    assert isinstance(result["result"], str) and result["items"][0]["type"] == "text"


def _msg(role, *contents):
    return {"type": "message", "role": role, "contents": list(contents)}


def _text(text):
    return {"type": "text", "text": text}


def _call(call_id, name, arguments):
    return {"type": "function_call", "call_id": call_id, "name": name, "arguments": arguments}


def _result(call_id, result, **extra):
    return {"type": "function_result", "call_id": call_id, "result": result, **extra}


def _ep(messages, inp="check the expense"):
    return adapt({"agent": "a", "input": inp, "messages": messages}, json.loads(MAP.read_text(encoding="utf-8")), base=MAP.parent)


def test_tool_calls_results_errors_and_message_order():
    raw_messages = [
        _msg("user", _text("check the expense")),
        _msg("assistant", _text("Checking policy."), _call("c1", "lookup", '{"category": "travel"}'), _call("c2", "submit", {"amount": 640})),
        _msg("tool", _result("c2", "", exception="FunctionInvocationError"), _result("c1", '{"note": "no errors"}')),
        _msg("assistant", _text("Please confirm.")),
        _msg("user", _text("Try again.")),
        _msg("assistant", _call("c3", "retry", "{bad"), _call("c4", "check", None)),
        _msg("tool", _result("c3", "rejected"), _result("c4", "ok")),
        _msg("assistant", _text("Unable to submit.")),
    ]
    ep = _ep(raw_messages)
    expected = [
        ("lookup", {"category": "travel"}, "c1", '{"note": "no errors"}', False),
        ("submit", {"amount": 640}, "c2", "FunctionInvocationError", True),
        ("retry", {"raw": "{bad"}, "c3", "rejected", False),
        ("check", {}, "c4", "ok", False),
    ]
    assert [(c.name, c.arguments, c.call_id, c.result, c.error) for c in ep.tool_calls] == expected
    assert [(m.role, m.content) for m in ep.messages[1:]] == [
        ("assistant", "Checking policy."), ("assistant", "Please confirm."), ("user", "Try again."),
        ("assistant", ""), ("assistant", "Unable to submit."),
    ]

    (document,) = to_docs([{"agent": "a", "input": "check the expense", "messages": raw_messages}],
                          json.loads(MAP.read_text(encoding="utf-8")), service="example", base=MAP.parent)
    assert [(c.name, c.args, c.call_id, c.result, c.error) for c in from_otlp(document).tools] == expected


def test_unpaired_results_unknown_content_and_older_role_shape_are_handled():
    ep = _ep([
        _msg("tool", _result("ghost", "late")),
        {"type": "message", "role": {"value": "assistant"}, "contents": [{"type": "text_reasoning", "text": "hmm"}, "x", _text("  "), _text("hi")]},
        "not a message",
    ])
    assert ep.tool_calls == []
    assert [(m.role, m.content) for m in ep.messages[1:]] == [("assistant", "hi")]
