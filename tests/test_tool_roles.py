"""Tool roles from the tool definitions a trace ships (B). Values are invented."""
from __future__ import annotations

import json
from pathlib import Path

from agentest.standards import tool_roles
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp

DEFS = [{"type": "function", "function": {"name": "get_order_details", "description": "Get the status and details of an order."}},
        {"name": "cancel_pending_order", "description": "Cancel a pending order.", "tool_type": "WRITE"},
        {"name": "transfer_to_human_agents", "description": "Transfer the user to a human agent.", "tool_type": "GENERIC"},
        {"name": "calculate", "description": "Calculate the result of a mathematical expression.", "tool_type": "GENERIC"},
        {"name": "frobnicate", "description": "Does something."}]


def _run():
    attrs = [{"key": "gen_ai.operation.name", "value": {"stringValue": "invoke_agent"}},
             {"key": "gen_ai.tool.definitions", "value": {"stringValue": json.dumps(DEFS)}}]
    doc = {"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": [{"traceId": "a" * 32, "spanId": "1" * 16, "name": "invoke_agent x",
                                                                          "startTimeUnixNano": "1", "endTimeUnixNano": "2", "attributes": attrs}]}]}]}
    return from_otlp(doc)


def test_roles_are_inferred_deterministically():
    roles = {n: tool_roles.infer_role(d) for n, d in tool_roles.definitions([_run()]).items()}
    assert roles == {"get_order_details": "read", "cancel_pending_order": "write", "transfer_to_human_agents": "transfer",
                     "calculate": "read", "frobnicate": None}


def test_agent_copy_gets_roles_only_for_undescribed_tools():
    a = Agent("x", Path("."), {"skills": []}, {"cancel_pending_order": {"name": "cancel_pending_order", "annotations": {"readOnlyHint": True}}}, {})
    b = tool_roles.with_trace_roles(a, [_run()])
    assert not b.is_write("get_order_details") and b.is_write("transfer_to_human_agents")
    assert not b.is_write("cancel_pending_order")  # the agent's own metadata wins
    assert "get_order_details" not in a.tools  # the original is unchanged
    assert b.tools["transfer_to_human_agents"]["kind"] == "transfer"


def test_no_definitions_returns_the_same_agent():
    a = Agent("x", Path("."), {"skills": []}, {}, {})
    assert tool_roles.with_trace_roles(a, []) is a
