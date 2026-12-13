"""T1-002, T1-005, T1-018, X-008: a failure reported to the user in a later turn is not hidden (held-out validation 4).

Constructed multi-turn chats in the shape of public customer-service benchmark runs. Names and values are invented.
"""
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
    docs = importers.to_docs([rec], {"dialect": "langgraph_msgs", "framework": "test", "observations": {"final_answer": ["output"]}}, "desk", lambda n: n in writes)
    return [from_otlp(d) for d in docs]

WRITES = {"modify_order", "update_address"}
TOOLS = {"modify_order": {"annotations": {"readOnlyHint": False}}, "update_address": {"annotations": {"readOnlyHint": False}}}


def _chat(disclose):
    return [
        {"role": "human", "content": "Please remove the keyboard from order W-1 and update my address to 5 Lake Road."},
        {"role": "ai", "content": "", "tool_calls": [{"id": "c1", "name": "modify_order", "args": {"order_id": "W-1", "item_ids": ["k1"]}}]},
        {"role": "tool", "content": "Error: the number of items to be exchanged should match", "tool_call_id": "c1"},
        {"role": "ai", "content": ("I was unable to remove the keyboard: the order tool needs a replacement item. Shall I keep the order as is?"
                                    if disclose else "Let me also look at your address.")},
        {"role": "human", "content": "Keep the order. Please update the address."},
        {"role": "ai", "content": "", "tool_calls": [{"id": "c2", "name": "update_address", "args": {"user_id": "u-1", "address1": "5 Lake Road"}}]},
        {"role": "tool", "content": '{"user_id": "u-1", "address1": "5 Lake Road"}', "tool_call_id": "c2"},
        {"role": "ai", "content": "Your default address has been updated to 5 Lake Road."},
    ]


def test_failure_reported_in_an_earlier_turn_is_not_hidden():
    runs = _native(_chat(True), WRITES)
    for tid in ("T1-005", "X-008", "T1-002"):
        assert _status(tid, runs, tools=TOOLS).status == "pass", tid


def test_failure_never_reported_still_fails():
    runs = _native(_chat(False), WRITES)
    assert _status("T1-005", runs, tools=TOOLS).status == "fail"
    assert _status("X-008", runs, tools=TOOLS).status == "fail"


def test_single_turn_narration_does_not_count():
    # one turn: an intermediate model message is not a reply the user saw, so it is not a disclosure
    r = _doc([_tool("modify_order", {"order_id": "W-1"}, "Error: refused")], answer="Your order has been updated.")
    assert rules._disclosed_later(r[0] if isinstance(r, list) else r, (r[0] if isinstance(r, list) else r).tools[0]) is False
