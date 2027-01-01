"""MCP and A2A protocol spans, and GenAI span names without an operation attribute, route to the existing checks.

The traces under tests/fixtures/protocol_spans are constructed examples in the shapes the OpenTelemetry MCP conventions
and A2A JSON-RPC clients record. Without this reading the MCP-only trace has no tool call and the checks give n/a.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp, read_otlp_file
from agentest.standards.span_mapping import compile_mapping

FIX = Path(__file__).parent / "fixtures" / "protocol_spans"


def _run(name):
    (doc,) = read_otlp_file(FIX / f"{name}.otlp.json")
    return from_otlp(doc)


def _agent(tools):
    return Agent("use-case", Path("."), {"skills": []}, tools, {})


def test_mcp_tools_call_spans_are_tool_calls():
    r = _run("mcp_client_spans")
    assert [t.name for t in r.tools] == ["get_order", "delete_order"]  # resources/read is not a tool call
    assert r.tools[0].args == {"order_id": "ORD-1042"}
    assert "shipped" in r.tools[0].result
    assert all(t.attrs["agentest.mcp.server"] == "orders.mcp.internal" for t in r.tools)


def test_mcp_span_under_its_execute_tool_span_counts_once():
    r = _run("mcp_under_execute_tool")
    assert [t.name for t in r.tools] == ["get_order"]
    t = r.tools[0]
    assert t.attrs["agentest.mcp.server"] == "orders.mcp.internal"
    assert "shipped" in t.result  # the result recorded only on the MCP span is joined onto the call
    assert len(r.rollups) == 1


def test_mcp_only_trace_now_gets_an_allowlist_verdict():
    r = _run("mcp_client_spans")
    declared = {"get_order": {"annotations": {"readOnlyHint": True}}}
    res = rules.evaluate(_agent(declared), [r], ids=["T5-001"])["T5-001"]
    assert res.status == "fail" and "delete_order" in res.detail
    both = dict(declared, delete_order={"annotations": {"readOnlyHint": False}})
    assert rules.evaluate(_agent(both), [r], ids=["T5-001"])["T5-001"].status == "pass"


def test_a2a_send_is_a_delegation_not_a_handoff():
    r = _run("a2a_message_send")
    sub = [s for s in r.spans if s["op"] == "invoke_agent" and not s["root"]]
    assert [s["agent"] for s in sub] == ["billing-agent"]
    a = sub[0]["attrs"]
    assert a["agentest.a2a.delegation"] == "true" and a["agentest.a2a.task_id"] == "task-31" and a["agentest.a2a.context_id"] == "ctx-5"
    assert r.handoffs == []  # the delegation returns to the caller, so default handoff checks read it as before


def test_a2a_delegation_reaches_the_multi_agent_pack():
    from agentest.standards.packs._common import handoffs_of

    r = _run("a2a_message_send")
    assert [(a, b) for a, b, _ in handoffs_of(r)] == [("support-agent", "billing-agent")]


def _span(name, attrs, sid="2" * 16):
    return {"traceId": "e" * 32, "spanId": sid, "parentSpanId": "1" * 16, "name": name, "startTimeUnixNano": "2", "endTimeUnixNano": "3",
            "attributes": [{"key": k, "value": {"stringValue": v}} for k, v in attrs.items()]}


def _doc(*spans):
    root = {"traceId": "e" * 32, "spanId": "1" * 16, "name": "invoke_agent a", "startTimeUnixNano": "1", "endTimeUnixNano": "9",
            "attributes": [{"key": "gen_ai.operation.name", "value": {"stringValue": "invoke_agent"}}]}
    return json.loads(json.dumps({"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": [root, *spans]}]}]}))


@pytest.mark.parametrize("child_first", [False, True], ids=["parent-first", "child-first"])
@pytest.mark.parametrize("use_map", [False, True], ids=["no-map", "unmatched-map"])
@pytest.mark.parametrize("repeat", [False, True], ids=["single", "repeat"])
def test_mcp_rollup_is_independent_of_export_order(child_first, use_map, repeat):
    # Both spans start at the same time. Only the parent's name identifies its operation.
    attrs = {"gen_ai.tool.call.arguments": '{"queue":"billing"}', "gen_ai.tool.call.result": '{"ok":true}'}
    parent = _span("execute_tool file_ticket", attrs)
    child = _span("tools/call file_ticket", {"mcp.method.name": "tools/call", **attrs}, sid="3" * 16)
    child["parentSpanId"] = parent["spanId"]
    spans = [child, parent] if child_first else [parent, child]
    if repeat:
        second = _span("execute_tool file_ticket", attrs, sid="4" * 16)
        second.update(startTimeUnixNano="4", endTimeUnixNano="5")
        spans.append(second)

    mapping = None
    if use_map:
        mapping = compile_mapping({"version": "agentest.span-map/1", "spans": [
            {"match": {"name": "absent"}, "operation": "chat"},
        ]})
    run = from_otlp(_doc(*spans), span_map=mapping)
    agent = _agent({"file_ticket": {"annotations": {"readOnlyHint": False, "idempotentHint": False}}})
    verdict = rules.evaluate(agent, [run], ids=["T1-006"])["T1-006"]
    assert verdict.status == ("fail" if repeat else "pass")
    assert [s["id"] for s in run.rollups] == [child["spanId"]]
    assert len(run.tools) == (2 if repeat else 1)


def test_genai_span_name_without_operation_attribute():
    r = from_otlp(_doc(_span("execute_tool lookup", {"gen_ai.tool.call.arguments": "{}"})))
    assert [t.name for t in r.tools] == ["lookup"]


def test_spans_that_name_their_operation_are_untouched():
    r = from_otlp(_doc(_span("tools/call lookup", {"mcp.method.name": "tools/call", "gen_ai.operation.name": "chat"})))
    assert r.tools == []
    r = from_otlp(_doc(_span("message/send", {"rpc.method": "message/send"})))  # no agent named: nothing is guessed
    assert [s["op"] for s in r.spans if not s["root"]] == [""]


def test_grpc_send_message_on_a_non_a2a_service_is_not_a_delegation():
    from agentest.standards.otel import protocol_shapes

    chat = {"rpc.system": "grpc", "rpc.service": "google.chat.v1.ChatService", "rpc.method": "SendMessage",
            "server.address": "chat.googleapis.com"}
    a2a = {"rpc.system": "grpc", "rpc.service": "a2a.v1.A2AService", "rpc.method": "SendMessage", "server.address": "billing-agent"}
    rpc = {"rpc.system": "jsonrpc", "rpc.method": "message/send", "server.address": "billing-agent"}
    attrs = [dict(chat), dict(a2a), dict(rpc)]
    protocol_shapes([{"spanId": str(i), "name": "SendMessage"} for i in range(3)], attrs)
    assert "gen_ai.operation.name" not in attrs[0]
    assert attrs[1]["agentest.a2a.delegation"] == attrs[2]["agentest.a2a.delegation"] == "true"
