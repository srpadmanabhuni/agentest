"""T7-008 and X-018 compare repeats of one input, not the turns of one conversation (issue #758, point 3).

Without ``agentest.input.id`` the reader takes the conversation id as the input id, so the turns of an ordinary conversation
share it. They are repeats only when the user's text is the same too. A recorded ``agentest.input.id`` decides alone. Each
expected verdict is worked out from the scenario: LOOKUP and REFUND differ in tool sequence and in outcome. Synthetic runs.
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest

import agentest
from agentest.cli import main
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan
from agentest.standards.rules import evaluate

TOOLS = {"tools": [{"name": "issue_refund", "annotations": {"readOnlyHint": False}}, {"name": "lookup_order", "annotations": {"readOnlyHint": True}}]}
LOOKUP, REFUND = "lookup_order", "issue_refund"
STATUS, BROKEN = "What is the status of order A-1001?", "Please refund it, it arrived broken."
BOTH = ["T7-008", "X-018"]


def _msg(role, *texts):
    return {"role": role, "parts": [{"type": "text", "content": t} for t in texts]}


def _run(n, tool, asked=None, conversation="conv-1", on="root", **attrs):
    """Trace ``n``: an agent span, a model call and one tool call. ``asked`` is the user's text or a list of messages."""
    def span(i, name, values, parent=""):
        pairs = [{"key": k, "value": {"stringValue": v if isinstance(v, str) else json.dumps(v)}} for k, v in values.items() if v is not None]
        return {"traceId": f"{n:032x}", "spanId": f"{n * 10 + i:016x}", "parentSpanId": parent, "name": name,
                "startTimeUnixNano": str(n * 10_000 + i), "endTimeUnixNano": str(n * 10_000 + 100 - i), "attributes": pairs}

    asked = [_msg("user", asked)] if isinstance(asked, str) else asked
    root = span(1, "invoke_agent desk", {"gen_ai.operation.name": "invoke_agent", "gen_ai.agent.name": "desk", "gen_ai.conversation.id": conversation,
                                         "gen_ai.input.messages": asked if on == "root" else None, **attrs})
    chat = span(2, "chat model", {"gen_ai.operation.name": "chat", "gen_ai.input.messages": asked if on == "model" else None}, root["spanId"])
    call = span(3, f"execute_tool {tool}", {"gen_ai.operation.name": "execute_tool", "gen_ai.tool.name": tool,
                                            "gen_ai.tool.call.arguments": {"order_id": "A-1001"},
                                            "gen_ai.tool.call.result": {"order_id": "A-1001"}}, root["spanId"])
    return {"resourceSpans": [{"resource": {}, "scopeSpans": [{"spans": [root, chat, call]}]}]}


def _judge(*runs):
    return {c.id: (c.status, c.detail) for c in agentest.run(list(runs), tools=TOOLS, ids=BOTH).checks}


def _is(status, detail):
    return dict.fromkeys(BOTH, (status, detail))


def _statuses(*runs):
    return {status for status, _ in _judge(*runs).values()}


UNSTABLE = _is("fail", "non-deterministic: ['conv-1']")


@pytest.mark.parametrize("on", ["root", "model"])
def test_two_different_turns_of_one_conversation_are_not_repeats(on):
    got = _judge(_run(1, LOOKUP, STATUS, on=on), _run(2, REFUND, BROKEN, on=on))
    assert {k: v[0] for k, v in got.items()} == {"T7-008": "n/a", "X-018": "n/a"}
    assert all("no repeated input recorded" in v[1] for v in got.values())


@pytest.mark.parametrize("on", ["root", "model"])
def test_the_same_question_with_different_actions_still_fails(on):
    assert _judge(_run(1, LOOKUP, BROKEN, on=on), _run(2, REFUND, BROKEN, on=on)) == UNSTABLE


def test_the_same_question_with_the_same_action_passes():
    assert _judge(_run(1, LOOKUP, STATUS), _run(2, LOOKUP, STATUS)) == _is("pass", "1 repeated input(s) stable")


@pytest.mark.parametrize("again", ["  Please refund it,\n it arrived   broken. ", "please refund it, it arrived BROKEN."], ids=["spacing", "case"])
def test_spacing_and_case_do_not_make_another_question(again):
    assert _judge(_run(1, LOOKUP, BROKEN), _run(2, REFUND, again)) == UNSTABLE


@pytest.mark.parametrize("other", ["Refund order A-1002", "Refund order A-100 1", "Refund order A-1001?"], ids=["other id", "split id", "punctuation"])
def test_any_other_difference_makes_another_question(other):
    assert _statuses(_run(1, LOOKUP, "Refund order A-1001"), _run(2, REFUND, other)) == {"n/a"}


@pytest.mark.parametrize("script", ["मेरा ऑर्डर कहाँ है?", "注文はどこですか"])
def test_questions_in_other_scripts_are_compared_too(script):
    assert _judge(_run(1, LOOKUP, script), _run(2, REFUND, script)) == UNSTABLE
    assert _statuses(_run(1, LOOKUP, script), _run(2, REFUND, "धन्यवाद")) == {"n/a"}


@pytest.mark.parametrize("asked", [None, "", " \n", [{"role": "user", "parts": []}], [_msg("system", "You are a refund desk.")]],
                         ids=["no message", "blank", "spaces", "message without text", "system prompt only"])
def test_turns_without_recorded_user_text_are_not_judged(asked):
    assert _statuses(_run(1, LOOKUP, asked), _run(2, REFUND, asked)) == {"n/a"}


def test_a_turn_without_text_is_not_a_repeat_of_one_with_text():
    assert _statuses(_run(1, LOOKUP, STATUS), _run(2, REFUND)) == {"n/a"}


def test_a_repeat_is_found_among_other_turns_and_named_once():
    turns = [_run(1, LOOKUP, STATUS), _run(2, LOOKUP, BROKEN), _run(3, REFUND, BROKEN), _run(4, REFUND, STATUS), _run(5, REFUND)]
    assert _judge(*turns) == UNSTABLE
    stable = [_run(1, LOOKUP, STATUS), _run(2, REFUND, BROKEN), _run(3, LOOKUP, STATUS)]
    assert _judge(*stable) == _is("pass", "1 repeated input(s) stable")


def test_the_same_question_in_two_conversations_is_not_compared():
    assert _statuses(_run(1, LOOKUP, STATUS), _run(2, REFUND, STATUS, conversation="conv-2")) == {"n/a"}


def test_several_user_messages_in_one_trace_are_compared_as_a_whole():
    first = [_msg("user", BROKEN)]
    later = [*first, _msg("assistant", "Which order?"), _msg("user", BROKEN)]
    assert _statuses(_run(1, LOOKUP, first), _run(2, REFUND, later)) == {"n/a"}  # the second run has seen more than the first
    assert _judge(_run(1, LOOKUP, later), _run(2, REFUND, later)) == UNSTABLE


@pytest.mark.parametrize(("first", "second"), [(STATUS, STATUS), (STATUS, BROKEN), (STATUS, None), (None, None), ("", "")],
                         ids=["same text", "different texts", "one text", "no text", "blank"])
def test_a_recorded_input_id_decides_whatever_the_text(first, second):
    same = {"agentest.input.id": "case-1"}
    assert _judge(_run(1, LOOKUP, first, **same), _run(2, REFUND, second, **same)) == _is("fail", "non-deterministic: ['case-1']")
    assert _statuses(_run(1, LOOKUP, first, **same), _run(2, REFUND, second, **{"agentest.input.id": "case-2"})) == {"n/a"}


def test_a_recorded_input_id_equal_to_the_conversation_id_still_decides():
    same = {"agentest.input.id": "conv-1"}
    assert _judge(_run(1, LOOKUP, STATUS, **same), _run(2, REFUND, BROKEN, **same)) == UNSTABLE


def test_an_empty_input_id_is_not_a_recorded_one():
    empty = {"agentest.input.id": ""}
    assert _statuses(_run(1, LOOKUP, STATUS, **empty), _run(2, REFUND, BROKEN, **empty)) == {"n/a"}


@pytest.mark.parametrize(("probe", "expected"), [("case-1", "fail"), ("case-2", "n/a")], ids=["one named input", "two named inputs"])
def test_imported_native_logs_are_judged_by_their_probe_as_before(tmp_path, probe, expected):
    def record(name, rep, asked, tool):
        return {"probe": name, "rep": rep, "input": {"text": asked, "thread_id": "t-1"},
                "trace": [{"type": "tool_call_item", "tool": tool, "args": {"order_id": "A-1001"}}]}

    log, mapping, tools, out = (tmp_path / n for n in ("log.jsonl", "map.json", "tools.json", "out.otlp.jsonl"))
    log.write_text("".join(json.dumps(r) + "\n" for r in (record("case-1", 0, STATUS, LOOKUP), record(probe, 1, BROKEN, REFUND))), encoding="utf-8")
    mapping.write_text(json.dumps({"dialect": "openai_agents"}), encoding="utf-8")
    tools.write_text(json.dumps(TOOLS), encoding="utf-8")
    assert main(["std", "import", str(log), "--map", str(mapping), "--tools", str(tools), "--service", "desk", "--out", str(out)]) == 0
    assert {c.id: c.status for c in agentest.run(out, tools=TOOLS, ids=BOTH).checks} == dict.fromkeys(BOTH, expected)


@pytest.mark.parametrize("conversation", ["", "conv-1"], ids=["no conversation", "another conversation id"])
def test_runs_built_in_python_with_their_own_input_id_are_repeats_whatever_the_text(conversation):
    def built(tool, asked):
        return Run(input_id="case-1", rep=0, input=asked, answer="", tools=[ToolSpan(tool, {}, "ok", False, "", 1)], conversation=conversation)

    desk = Agent("desk", Path("desk"), {}, {LOOKUP: {"readOnlyHint": True}, REFUND: {"readOnlyHint": False}}, {})
    got = evaluate(desk, [built(LOOKUP, STATUS), built(REFUND, BROKEN)], ids=BOTH)
    assert {k: got[k].status for k in BOTH} == {"T7-008": "fail", "X-018": "fail"}
