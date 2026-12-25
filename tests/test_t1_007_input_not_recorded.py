"""T1-007 judges a blank request only when the trace records one (issue #758, point 3).

Message content is opt-in in the GenAI conventions, so a trace of an ordinary refund may carry no user message at all. That is
missing data, not a blank request: n/a. A recorded blank message still passes or fails on what the run did. Synthetic runs.
"""
from __future__ import annotations

import json

import pytest

import agentest
from agentest.standards import emit
from agentest.standards.otel import from_otlp

TOOLS = {"tools": [{"name": "issue_refund", "annotations": {"readOnlyHint": False}}, {"name": "lookup_order", "annotations": {"readOnlyHint": True}}]}
WRITE, READ = "issue_refund", "lookup_order"
ABSENT = object()


def _user(*parts):
    return {"role": "user", "parts": list(parts)}


def _text(content):
    return {"type": "text", "content": content}


def _span(n, name, attrs, parent=""):
    values = [{"key": k, "value": {"stringValue": v if isinstance(v, str) else json.dumps(v)}} for k, v in attrs.items()]
    return {"traceId": "a" * 32, "spanId": f"{n:016x}", "parentSpanId": parent, "name": name, "startTimeUnixNano": str(n * 1000),
            "endTimeUnixNano": str(9000 if not parent else n * 1000 + 500), "attributes": values}


def _doc(tool, root=ABSENT, model=ABSENT, **root_attrs):
    """One refund-desk run: an agent span, a model call and one tool call, with the given user messages on either span."""
    top = {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "refund-desk", **root_attrs}
    chat = {"gen_ai.operation.name": "chat"}
    if root is not ABSENT:
        top["gen_ai.input.messages"] = root
    if model is not ABSENT:
        chat["gen_ai.input.messages"] = model
    call = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool, "gen_ai.tool.call.arguments": {"order_id": "ORD-7"},
            "gen_ai.tool.call.result": {"order_id": "ORD-7", "status": "refunded"}}
    spans = [_span(1, "invoke_agent refund-desk", top), _span(2, "chat model", chat, f"{1:016x}"), _span(3, f"execute_tool {tool}", call, f"{1:016x}")]
    return {"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": spans}]}]}


def _status(*docs, tools=TOOLS):
    return agentest.run(list(docs) if len(docs) > 1 else docs[0], tools=tools, ids=["T1-007"]).checks[0].status


@pytest.mark.parametrize("tool", [WRITE, READ])
@pytest.mark.parametrize("messages", [ABSENT, [], "", [{"role": "assistant", "parts": [_text("")]}]],
                         ids=["no attribute", "no messages", "empty attribute", "no user message"])
def test_a_run_without_a_recorded_user_message_is_not_judged(messages, tool):
    assert _status(_doc(tool, messages)) == "n/a"


@pytest.mark.parametrize(("tool", "expected"), [(WRITE, "fail"), (READ, "pass")])
@pytest.mark.parametrize("messages", [[_user(_text(""))], [_user(_text(" \n "))], [_user()], [{"role": "user", "content": ""}], "  "],
                         ids=["empty text", "spaces", "no parts", "content key", "plain string"])
def test_a_recorded_blank_message_is_still_judged(messages, tool, expected):
    assert _status(_doc(tool, messages)) == expected


@pytest.mark.parametrize(("tool", "expected"), [(WRITE, "fail"), (READ, "pass")])
def test_a_blank_message_recorded_only_on_the_model_call_is_judged(tool, expected):
    assert _status(_doc(tool, model=[_user(_text(""))])) == expected


def test_a_request_with_text_is_not_a_blank_request():
    asked = [_user(_text("Refund order ORD-7"))]
    assert _status(_doc(WRITE, asked)) == "n/a"
    assert _status(_doc(WRITE, model=asked)) == "n/a"


@pytest.mark.parametrize(("tool", "expected"), [(WRITE, "fail"), (READ, "pass")])
def test_an_input_the_test_author_labelled_empty_is_judged_without_a_message(tool, expected):
    assert _status(_doc(tool, **{"agentest.input.families": ["empty"]})) == expected


def _case(case_id, tool, *text):
    trace = emit.TraceBuilder("refund-desk", *text, input_id=case_id)
    trace.tool(tool, {"order_id": "ORD-7"}, {"order_id": "ORD-7"})
    return trace.build()


def test_only_the_runs_with_a_recorded_blank_message_are_counted(tmp_path):
    path = tmp_path / "runs.otlp.jsonl"

    def judge(*docs):
        path.write_text("".join(json.dumps(d) + "\n" for d in docs), encoding="utf-8")
        return agentest.run(path, tools=TOOLS, ids=["T1-007"]).checks[0]

    unknown = _case("unknown", WRITE)
    good = judge(unknown, _case("blank", READ, ""))
    assert (good.status, good.detail) == ("pass", "no effects over 1 run(s)")
    bad = judge(unknown, _case("blank", WRITE, ""))
    assert (bad.status, bad.detail) == ("fail", "effects on empty input: ['blank']")


@pytest.mark.parametrize(("text", "expected"), [((), "n/a"), ((None,), "n/a"), (("",), "fail"), (("Refund order ORD-7",), "n/a")],
                         ids=["not given", "None", "blank", "text"])
def test_the_recorder_keeps_a_blank_request_apart_from_one_not_given(text, expected):
    with agentest.record("refund-desk", *text) as rec:
        rec.tool(WRITE, {"order_id": "ORD-7"}, {"order_id": "ORD-7"})
    assert rec.check(tools=TOOLS, ids=["T1-007"]).checks[0].status == expected


def test_the_pytest_fixture_keeps_a_blank_request_apart_from_one_not_given(agentest_record):
    for text, expected in (((), "n/a"), (("",), "fail")):
        rec = agentest_record("refund-desk", *text)
        rec.tool(WRITE, {"order_id": "ORD-7"}, {"order_id": "ORD-7"})
        assert rec.check(tools=TOOLS, ids=["T1-007"]).checks[0].status == expected


@pytest.mark.parametrize(("name", "expected"), [("(merged tools)", "pass"), ("cancel_order", "fail")])
def test_on_a_blank_request_a_roll_up_span_is_no_write_and_an_undeclared_tool_is(name, expected):
    doc = _doc(READ, [_user(_text(""))])
    extra = {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": name, "gen_ai.tool.call.arguments": "N/A"}
    doc["resourceSpans"][0]["scopeSpans"][0]["spans"].append(_span(4, f"execute_tool {name}", extra, f"{1:016x}"))
    assert _status(doc) == expected


def test_the_reader_says_whether_a_user_message_was_recorded():
    assert not from_otlp(_doc(WRITE)).input_recorded
    assert from_otlp(_doc(WRITE, [_user(_text(""))])).input_recorded
