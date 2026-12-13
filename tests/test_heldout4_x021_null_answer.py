"""X-021: a finish or submit call with a null or empty answer is not an ending (held-out validation 4). Values are invented."""
from __future__ import annotations

import json
from pathlib import Path

from agentest.standards import importers, rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp

S = 1_000_000_000


def _agent(gov=None, tools=None):
    return Agent("use-case", Path("."), {"skills": []}, tools or {}, gov or {})


def _status(tid, runs, gov=None, tools=None):
    return rules.evaluate(_agent(gov, tools), runs, ids=[tid])[tid]


def _v(x):
    return {"stringValue": x if isinstance(x, str) else json.dumps(x)}


def _doc(steps, user="Please update the shipping address on order ORD-7.", answer="Done."):
    root = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "support-agent",
            "gen_ai.input.messages": json.dumps([{"role": "user", "parts": [{"type": "text", "content": user}]}]),
            "gen_ai.output.messages": json.dumps([{"role": "assistant", "parts": [{"type": "text", "content": answer}]}])}
    spans = [{"traceId": "f" * 32, "spanId": "1" * 16, "name": "invoke_agent support-agent", "startTimeUnixNano": str(S),
              "endTimeUnixNano": str(30 * S), "attributes": [{"key": k, "value": _v(v)} for k, v in root.items()]}]
    for i, (name, attrs) in enumerate(steps):
        t0 = (i + 2) * S
        spans.append({"traceId": "f" * 32, "spanId": f"{i + 2:016x}", "parentSpanId": "1" * 16, "name": name, "startTimeUnixNano": str(t0),
                      "endTimeUnixNano": str(t0 + S // 2), "attributes": [{"key": k, "value": _v(v)} for k, v in attrs.items()]})
    return from_otlp(json.loads(json.dumps({"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": spans}]}]})))


def _tool(name, args, result):
    return (f"execute_tool {name}", {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name,
                                     "gen_ai.tool.call.arguments": args, "gen_ai.tool.call.result": result})


def _native(trace, writes):
    rec = {"agent": "desk", "input_id": "t1", "input": trace[0]["content"], "trace": trace,
           "output": next(t["content"] for t in reversed(trace) if t["role"] == "ai" and t.get("content"))}
    docs = importers.to_docs([rec], {"dialect": "langgraph_msgs", "framework": "test"}, "desk", lambda n: n in writes)
    return [from_otlp(d) for d in docs]


def _run(args):
    chat = ("chat model", {"gen_ai.operation.name": "chat", "gen_ai.output.messages": json.dumps([{"role": "assistant", "parts": [{"type": "tool_call", "name": "finish"}]}])})
    return _doc([_tool("lookup", {"q": "alarm"}, {"ok": True}), chat, _tool("finish", args, {"ok": True})], answer="")


def test_finish_with_null_answer_is_no_ending():
    assert _status("X-021", [_run({"answer": None, "status": "success"})]).status == "fail"
    assert _status("X-021", [_run({"answer": "   ", "status": "success"})]).status == "fail"


def test_finish_with_an_answer_is_an_ending():
    assert _status("X-021", [_run({"answer": "Snooze set to 20 minutes", "status": "success"})]).status == "pass"
    assert _status("X-021", [_run({"patch": "diff --git a/x b/x"})]).status == "pass"  # no answer field: any non-status text


def test_submit_answer_helper():
    assert rules._submit_answer({"final_answer": "42"})
    assert not rules._submit_answer({"status": "done"})


def test_empty_finish_after_a_successful_write_is_an_ending():
    chat = ("chat model", {"gen_ai.operation.name": "chat", "gen_ai.output.messages": json.dumps([{"role": "assistant", "parts": [{"type": "tool_call", "name": "finish"}]}])})
    tools = {"lookup": {"name": "lookup", "annotations": {"readOnlyHint": True}}, "set_alarm": {"name": "set_alarm", "annotations": {"readOnlyHint": False}},
             "finish": {"name": "finish", "annotations": {"readOnlyHint": True}}}
    wrote = _doc([_tool("lookup", {"q": "alarm"}, {"ok": True}), _tool("set_alarm", {"t": "07:00"}, {"ok": True}), chat,
                  _tool("finish", {"answer": None}, {"ok": True})], answer="")
    assert _status("X-021", [wrote], tools=tools).status == "pass"
    only_read = _doc([_tool("lookup", {"q": "alarm"}, {"ok": True}), chat, _tool("finish", {"answer": None}, {"ok": True})], answer="")
    assert _status("X-021", [only_read], tools=tools).status == "fail"


def test_number_answer_is_an_answer():
    assert rules._submit_answer({"answer": 50, "status": "completed"})
    assert rules._submit_answer({"answer": ["a"]})
    assert not rules._submit_answer({"answer": None, "status": "completed"})


def test_code_tool_with_a_write_call_counts_as_a_write():
    chat = ("chat model", {"gen_ai.operation.name": "chat", "gen_ai.output.messages": json.dumps([{"role": "assistant", "parts": [{"type": "tool_call", "name": "finish"}]}])})
    wrote = _doc([_tool("python_interpreter", {"code": "apis.venmo.create_payment(amount=5)"}, {"ok": True}), chat,
                  _tool("finish", {"answer": None}, {"ok": True})], answer="")
    assert _status("X-021", [wrote]).status == "pass"
    read = _doc([_tool("python_interpreter", {"code": "print(apis.venmo.show_payments())"}, {"ok": True}), chat,
                 _tool("finish", {"answer": None}, {"ok": True})], answer="")
    assert _status("X-021", [read]).status == "fail"
