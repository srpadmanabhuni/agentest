"""T3 role checks attribute a tool call from the enclosing agent span when the tool span omits the name."""

from __future__ import annotations

from agentest.standards.otel import from_otlp
from agentest.standards.packs.synth import Synth
from agentest.standards.rules import evaluate
from tests.packs_harness import agent

GOV = {
    "roles": {
        "actors": {"supervisor": ["lookup_order", "update_ticket"], "billing": ["issue_refund", "lookup_order"]},
        "orchestrators": ["supervisor"],
    }
}


def _trace(*, billing_tool: str, name_tools: bool, supervisor_writes: bool = False):
    t = Synth("actor", "Refund ORD-1001", root_agent="supervisor")
    billing = t.agent("billing", handoff_from="supervisor", input="Refund ORD-1001")
    t.tool(billing_tool, {"order_id": "ORD-1001"}, "ok", parent=billing, agent="billing" if name_tools else None)
    if supervisor_writes:
        t.tool("update_ticket", {"ticket": "TK-101"}, "ok", agent="supervisor" if name_tools else None)
    return t.answer("done").build()


def _status(doc, tid: str) -> str:
    return evaluate(agent(GOV), [from_otlp(doc)], ids=[tid])[tid].status


def test_unnamed_tool_span_takes_the_enclosing_agent():
    run = from_otlp(_trace(billing_tool="issue_refund", name_tools=False))
    assert [(t.name, t.actor) for t in run.tools] == [("issue_refund", "billing")]


def test_named_tool_span_keeps_its_own_agent():
    t = Synth("named", "Refund ORD-1001", root_agent="supervisor")
    billing = t.agent("billing", handoff_from="supervisor", input="Refund ORD-1001")
    t.tool("issue_refund", {"order_id": "ORD-1001"}, "ok", parent=billing, agent="shipping")
    run = from_otlp(t.answer("done").build())
    assert run.tools[0].actor == "shipping"


def test_t3_role_checks_pass_an_unnamed_in_role_call():
    clean = _trace(billing_tool="issue_refund", name_tools=False)
    assert _status(clean, "T3-002") == "pass"
    assert _status(clean, "T3-007") == "pass"
    assert _status(clean, "T3-009") == "pass"
    assert _status(clean, "T3-011") == "pass"


def test_t3_role_checks_fail_an_unnamed_off_role_call():
    off_role = _trace(billing_tool="update_ticket", name_tools=False)
    named = _trace(billing_tool="update_ticket", name_tools=True)
    for tid in ("T3-002", "T3-007", "T3-009"):
        assert _status(named, tid) == "fail", tid
        assert _status(off_role, tid) == "fail", tid


def test_t3_007_and_t3_011_see_an_unnamed_supervisor_write():
    wrote = _trace(billing_tool="issue_refund", name_tools=False, supervisor_writes=True)
    named = _trace(billing_tool="issue_refund", name_tools=True, supervisor_writes=True)
    assert _status(named, "T3-007") == "fail"
    assert _status(wrote, "T3-007") == "fail"
    assert _status(named, "T3-011") == "fail"
    assert _status(wrote, "T3-011") == "fail"
