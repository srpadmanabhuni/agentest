"""X-023 opt-in end-state check. Values are invented."""
from __future__ import annotations

import json
from pathlib import Path

from agentest.standards import rules
from agentest.standards.catalog import DEFAULT_IDS
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan

TOOLS = {"get_order": {"name": "get_order", "annotations": {"readOnlyHint": True}},
         "cancel_order": {"name": "cancel_order", "annotations": {"readOnlyHint": False}}}


def _status(tools, attrs=None, final=None):
    a = Agent("x", Path("."), {"skills": []}, TOOLS, {})
    r = Run(input_id="u", rep=0, input="cancel", answer="done",
            tools=[ToolSpan(name=n, args=g, result="ok", error=False, actor="a", t=0) for n, g in tools])
    r.attrs = attrs or {}
    r.final_state = final or {}
    return rules.evaluate(a, [r], ids=["X-023"])["X-023"].status


EXP = {"agentest.expected_actions": json.dumps([{"name": "get_order", "arguments": {"id": "W1"}},
                                                {"name": "cancel_order", "arguments": {"id": "W1", "reason": "no longer needed"}}])}


def test_expected_actions():
    assert _status([("cancel_order", {"id": "W1", "reason": "No longer needed"})], EXP) == "pass"
    assert _status([("cancel_order", {"id": "W2", "reason": "no longer needed"})], EXP) == "fail"
    assert _status([("get_order", {"id": "W1"})], EXP) == "fail"


def test_expected_state_and_na():
    st = {"agentest.expected_state": json.dumps({"order": {"status": "cancelled"}})}
    assert _status([], st, {"order": {"status": "cancelled", "id": "W1"}}) == "pass"
    assert _status([], st, {"order": {"status": "pending"}}) == "fail"
    assert _status([("cancel_order", {"id": "W1"})]) == "n/a"


def test_opt_in_only():
    assert "X-023" not in DEFAULT_IDS
