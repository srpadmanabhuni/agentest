"""X-022 judges a SWE-agent style submit recorded as {"command": "submit"}. Values are invented."""
from __future__ import annotations

from pathlib import Path

from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan

TOOLS = {"edit": {"name": "edit", "annotations": {"readOnlyHint": False}}, "submit": {"name": "submit", "annotations": {"readOnlyHint": True}},
         "open": {"name": "open", "annotations": {"readOnlyHint": True}}}


def _t(name, args):
    return ToolSpan(name=name, args=args, result="ok", error=False, actor="agent", t=0)


def _status(tools):
    a = Agent("x", Path("."), {"skills": []}, TOOLS, {})
    return rules.evaluate(a, [Run(input_id="u", rep=0, input="fix it", answer="", tools=tools)], ids=["X-022"])["X-022"].status


def test_command_submit_with_no_edit_fails():
    assert _status([_t("open", {"command": "open a.py"}), _t("submit", {"command": "submit"})]) == "fail"


def test_command_submit_after_an_edit_passes():
    assert _status([_t("edit", {"command": "edit 1:2"}), _t("submit", {"command": "submit"})]) == "pass"
