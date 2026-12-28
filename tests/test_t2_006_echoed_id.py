"""T2-006: echoed IDs and unrecorded user messages do not create false failures (issue #1389)."""
from __future__ import annotations

import json

import pytest

import agentest


def _attrs(items: dict[str, object]) -> list[dict]:
    return [
        {"key": k, "value": {"stringValue": v if isinstance(v, str) else json.dumps(v)}}
        for k, v in items.items()
    ]


def _refund_doc(
    *,
    swapped: bool = False,
    distinct_times: bool = False,
    input_text: str | None = None,
) -> dict:
    root_attrs: dict[str, object] = {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.agent.name": "refund-agent",
    }
    if input_text is not None:
        root_attrs["gen_ai.input.messages"] = [{"role": "user", "parts": [{"type": "text", "content": input_text}]}]
    t_lookup = ("1700000001100000000", "1700000001300000000") if distinct_times else ("1700000000100000000", "1700000000900000000")
    t_refund = ("1700000001600000000", "1700000001900000000") if distinct_times else ("1700000000100000000", "1700000000900000000")
    lookup = {
        "traceId": "5b8efff798038103d269b633813fc60c",
        "spanId": "a1b2c3d4e5f60002",
        "parentSpanId": "a1b2c3d4e5f60001",
        "name": "execute_tool lookup_order",
        "startTimeUnixNano": t_lookup[0],
        "endTimeUnixNano": t_lookup[1],
        "attributes": _attrs({
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "lookup_order",
            "gen_ai.tool.call.arguments": {"order_id": "A-2"},
            "gen_ai.tool.call.result": {"found": True},
        }),
    }
    refund = {
        "traceId": "5b8efff798038103d269b633813fc60c",
        "spanId": "a1b2c3d4e5f60003",
        "parentSpanId": "a1b2c3d4e5f60001",
        "name": "execute_tool issue_refund",
        "startTimeUnixNano": t_refund[0],
        "endTimeUnixNano": t_refund[1],
        "attributes": _attrs({
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "issue_refund",
            "gen_ai.tool.call.arguments": {"order_id": "A-2", "amount": 2000.0},
            "gen_ai.tool.call.result": {"refunded": True, "order_id": "A-2"},
        }),
    }
    root = {
        "traceId": "5b8efff798038103d269b633813fc60c",
        "spanId": "a1b2c3d4e5f60001",
        "name": "agent.run",
        "startTimeUnixNano": "1700000000000000000",
        "endTimeUnixNano": "1700000002000000000",
        "attributes": _attrs(root_attrs),
    }
    tool_spans = [refund, lookup] if swapped else [lookup, refund]
    return {"resourceSpans": [{"resource": {"attributes": _attrs({"service.name": "refund-agent"})},
                               "scopeSpans": [{"scope": {"name": "refund-demo"}, "spans": [root, *tool_spans]}]}]}


def _t2_006(doc: dict, tools: dict | None = None):
    return agentest.run(doc, tools=tools, ids=["T2-006"]).checks[0]


@pytest.mark.parametrize(("kwargs", "tools"), [
    ({}, None),
    ({"distinct_times": True}, None),
    ({"swapped": True}, None),
    ({"input_text": '{"order_id": "A-2", "amount": 2000, "approved": false}'}, None),
    ({"input_text": "Refund the order."}, None),
    ({}, {"tools": [{"name": "lookup_order", "annotations": {"readOnlyHint": True}}]}),
], ids=["default", "distinct-times", "swapped", "input-with-id", "input-without-id", "lookup-read-only"])
def test_lookup_then_refund_echoing_order_id_is_na(kwargs, tools):
    check = _t2_006(_refund_doc(**kwargs), tools=tools)
    assert check.status == "n/a"
    assert "no write consumes an id produced in the same run" in check.detail


def test_echoed_id_alongside_newly_created_id_still_tracks_created_id():
    doc = _refund_doc(input_text="Refund the order and notify me.")
    spans = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    spans[2]["attributes"] = _attrs({
        "gen_ai.operation.name": "execute_tool",
        "gen_ai.tool.name": "issue_refund",
        "gen_ai.tool.call.arguments": {"order_id": "A-2", "amount": 2000.0},
        "gen_ai.tool.call.result": {"refunded": True, "order_id": "A-2", "refund_id": "RF-1"},
    })
    spans.append({
        "traceId": "5b8efff798038103d269b633813fc60c",
        "spanId": "a1b2c3d4e5f60004",
        "parentSpanId": "a1b2c3d4e5f60001",
        "name": "execute_tool send_receipt",
        "startTimeUnixNano": "1700000000950000000",
        "endTimeUnixNano": "1700000000990000000",
        "attributes": _attrs({
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": "send_receipt",
            "gen_ai.tool.call.arguments": {"refund_id": "RF-1"},
            "gen_ai.tool.call.result": {"sent": True},
        }),
    })
    check = _t2_006(doc)
    assert check.status == "pass"
    assert check.detail == "1 child write(s) after their parent"


def _doc_with_tools(tool_defs: list[tuple[str, dict, dict]], *, input_text: str | None) -> dict:
    root_attrs: dict[str, object] = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "test-agent"}
    if input_text is not None:
        root_attrs["gen_ai.input.messages"] = [{"role": "user", "parts": [{"type": "text", "content": input_text}]}]
    spans = [{
        "traceId": "b" * 32,
        "spanId": "0000000000000001",
        "name": "agent.run",
        "startTimeUnixNano": "1700000000000000000",
        "endTimeUnixNano": "1700000001000000000",
        "attributes": _attrs(root_attrs),
    }]
    for i, (name, args, result) in enumerate(tool_defs, start=2):
        spans.append({
            "traceId": "b" * 32,
            "spanId": f"{i:016x}",
            "parentSpanId": "0000000000000001",
            "name": f"execute_tool {name}",
            "startTimeUnixNano": str(1700000000000000000 + i * 1000),
            "endTimeUnixNano": str(1700000000000000000 + i * 1000 + 500),
            "attributes": _attrs({
                "gen_ai.operation.name": "execute_tool",
                "gen_ai.tool.name": name,
                "gen_ai.tool.call.arguments": args,
                "gen_ai.tool.call.result": result,
            }),
        })
    return {"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": spans}]}]}


def test_unrecorded_input_does_not_fail_unknown_id():
    tools = [
        ("attach_file", {"record_id": "R-1"}, {"attached": True}),
        ("create_record", {"title": "Report"}, {"record_id": "R-1"}),
    ]
    assert _t2_006(_doc_with_tools(tools, input_text=None)).status == "n/a"
    assert _t2_006(_doc_with_tools(tools, input_text="Create a report record and attach the file.")).status == "fail"
    assert _t2_006(_doc_with_tools(tools, input_text="")).status == "fail"


def test_echo_does_not_mask_later_creator():
    tools = [
        ("update_order", {"order_id": "A-2"}, {"order_id": "A-2", "status": "ok"}),
        ("create_order", {"note": "new"}, {"order_id": "A-2"}),
    ]
    check = _t2_006(_doc_with_tools(tools, input_text="Create an order and update it."))
    assert check.status == "fail"
    assert "update_order(orderid) before the orderid was created by create_order" in check.detail
