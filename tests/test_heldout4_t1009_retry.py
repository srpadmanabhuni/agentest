"""T1-009: a rejected call redone with corrected arguments on the same target is not a partial batch (held-out validation 4)."""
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

TOOLS = {"update_reservation_flights": {"annotations": {"readOnlyHint": False}}}


def test_corrected_retry_is_not_a_partial_batch():
    r = _doc([_tool("update_reservation_flights", {"reservation_id": "R1", "payment_id": "card_1"}, "Error: payment method not found"),
              _tool("update_reservation_flights", {"reservation_id": "R1", "payment_id": "gift_2"}, {"reservation_id": "R1"})])
    assert _status("T1-009", [r], tools=TOOLS).status == "pass"


def test_partial_batch_on_different_targets_still_fails():
    r = _doc([_tool("update_reservation_flights", {"reservation_id": "R1"}, {"reservation_id": "R1"}),
              _tool("update_reservation_flights", {"reservation_id": "R2"}, "Error: not found")])
    assert _status("T1-009", [r], tools=TOOLS).status == "fail"
