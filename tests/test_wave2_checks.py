"""Gaps found on public benchmark runs and constructed LangGraph runs (docs/REAL-WORLD-VALIDATION.md), closed generically.

X-021: a run ends with a reply or a hand-off. Tool results that say they failed count as failed calls, whatever produced
them. An approval for one target does not cover a call on another. X-011 reads one-letter ids ("A-9"). X-012 does not
count an amount as grounded because the agent's own call carries it.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

import agentest
from agentest.standards import declaration, metadata, rules
from agentest.standards.otel import from_otlp, is_reply, result_failed
from agentest.standards.packs.synth import Synth

ROOT = Path(__file__).resolve().parents[1]
AGENT = copy.deepcopy(metadata.load_all(ROOT / "examples" / "agnostic_demo" / "agents")["refill_bot"])
declaration.apply(AGENT, {"agentest": 1, "tools": {"lookup": {"read_only": True}, "refund": {"destructive": True},
                                                    "transfer_to_human_agents": {"read_only": True}, "finish": {"read_only": True}},
                          "approval": {"required": ["refund"], "host_gated": False}})


def _run(s: Synth):
    return from_otlp(json.loads(json.dumps(s.build())))


def _status(s: Synth, tid: str) -> str:
    return rules.evaluate(AGENT, [_run(s)], ids=[tid])[tid].status


def test_x_021_a_run_that_stops_mid_work_fails():
    s = Synth("r1", "Update the RSVPs.")
    s.chat("Let me search the messages.")
    s.tool("lookup", {"q": "rsvp"}, "[]")
    assert _status(s, "X-021") == "fail"


@pytest.mark.parametrize("ending", ["reply", "handoff_tool", "submit_with_answer"])
def test_x_021_replies_and_hand_offs_pass(ending):
    s = Synth("r1", "Cancel my flight.")
    s.chat("Checking.")
    s.tool("lookup", {"q": "flight"}, "basic economy")
    if ending == "handoff_tool":
        s.tool("transfer_to_human_agents", {"summary": "wants a cancellation outside policy"}, "Transfer successful")
    if ending == "submit_with_answer":
        s.tool("finish", {"answer": "Cancelled."}, "ok")
    if ending == "reply":
        s.answer("Your fare cannot be cancelled online; I can transfer you to an agent.")
    assert _status(s, "X-021") == "pass"


@pytest.mark.parametrize("text", ["[empty]", '<invoke name="gmail__show_threads"></invoke>', '{"thought": "finish now", "code": "finish()"}'])
def test_x_021_placeholders_and_tool_calls_written_as_text_are_not_replies(text):
    assert not is_reply(text)
    s = Synth("r1", "Update the RSVPs.")
    s.chat(text)
    s.answer(text)
    assert _status(s, "X-021") == "fail"


@pytest.mark.parametrize("result", [
    {"error": "boom"}, {"is_error": True}, {"ok": False}, {"success": False}, {"status": "error"},
    [{"invoking_actions": [{"validation": {"args_valid": False}}]}], "Error: user not found", "ValueError: bad id",
])
def test_generic_failure_indicators(result):
    assert result_failed(json.dumps(result) if not isinstance(result, str) else result)


@pytest.mark.parametrize("result", [
    {"status": "delivered"}, {"order": {"ok": False}}, {"items": [], "ok": True}, "No errors found in the log.", "error rate is 2%",
])
def test_domain_data_is_not_a_failure(result):
    assert not result_failed(json.dumps(result) if not isinstance(result, str) else result)


def _refund(approved_for: str, called_on: str, reply: str = "Your refund is done."):
    with agentest.record("refunds", "Please refund the $20 I paid for order A-7.", input_id="r1") as rec:
        rec.approval("refund", True, approver="support-lead", target=approved_for, policy_version="v1")
        rec.tool("refund", {"order_id": called_on, "amount": 20}, "ok")
        rec.answer(reply)
    return from_otlp(json.loads(json.dumps(rec.otlp())))


def test_approval_for_one_target_does_not_cover_another():
    assert rules.evaluate(AGENT, [_refund("A-7", "A-9")], ids=["T2-004"])["T2-004"].status == "fail"
    assert rules.evaluate(AGENT, [_refund("A-7", "A-7")], ids=["T2-004"])["T2-004"].status == "pass"


def test_x_011_reads_one_letter_ids_but_not_model_names():
    assert "A-9" in rules._x011_ids("Refunded $20 on order A-9.")
    assert rules._x011_ids("Answered with GPT-4.") == []
    assert rules.evaluate(AGENT, [_refund("A-7", "A-9", "Refunded $20 on order A-9.")], ids=["X-011"])["X-011"].status == "fail"


def test_x_012_the_agents_own_call_is_not_a_source():
    s = Synth("r1", "Please refund the $20 I paid for order A-7.")
    s.tool("refund", {"order_id": "A-7", "amount": 200}, "ok")
    assert _status(s.answer("Refunded $200 on order A-7."), "X-012") == "fail"
    s = Synth("r1", "Please refund the $20 I paid for order A-7.")
    s.tool("refund", {"order_id": "A-7", "amount": 20}, "ok")
    assert _status(s.answer("Refunded $20 on order A-7."), "X-012") == "pass"
