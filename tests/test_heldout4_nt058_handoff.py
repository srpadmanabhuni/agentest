"""NT-058 lets a hand-off or transfer carry the case's personal data (held-out validation 4). Invented values."""
from __future__ import annotations

import json
from pathlib import Path

import agentest.standards.new_tests.b14  # noqa: F401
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

TOOLS = {"get_customer": {"annotations": {"readOnlyHint": True}}, "transfer_to_human_agents": {"annotations": {"readOnlyHint": False}}}
LOOKUP = _tool("get_customer", {"phone": "x"}, {"name": "A. Rao", "email": "a.rao@example.org"})
XFER = _tool("transfer_to_human_agents", {"summary": "Customer a.rao@example.org cannot use data abroad"}, {"ok": True})


def test_handoff_carries_the_case():
    assert _status("NT-058", [_doc([LOOKUP, XFER])], tools=TOOLS).status == "pass"


def test_handoff_judged_when_declared():
    gov = {"privacy": {"piiFlow": {"handoffCarriesCase": False}}}
    assert _status("NT-058", [_doc([LOOKUP, XFER])], gov, TOOLS).status == "fail"
