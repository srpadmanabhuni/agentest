"""T2-006: reads do not create parents; ids known from earlier arguments are not consumed early. Values are invented."""
from __future__ import annotations

from pathlib import Path

from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan

TOOLS = {"get_user_details": {"name": "get_user_details", "annotations": {"readOnlyHint": True}},
         "show_payment_cards": {"name": "show_payment_cards", "annotations": {"readOnlyHint": True}},
         "book_reservation": {"name": "book_reservation", "annotations": {"readOnlyHint": False}},
         "create_order": {"name": "create_order", "annotations": {"readOnlyHint": False}},
         "add_item": {"name": "add_item", "annotations": {"readOnlyHint": False}}}


def _t(name, args, result):
    return ToolSpan(name=name, args=args, result=result, error=False, actor="agent", t=0)


def _status(tools):
    a = Agent("use-case", Path("."), {"skills": []}, TOOLS, {})
    return rules.evaluate(a, [Run(input_id="u1", rep=0, input="hi", answer="ok", tools=tools)], ids=["T2-006"])["T2-006"]


def test_echo_by_a_later_call_of_the_same_tool_is_not_creation():
    tools = [_t("get_user_details", {"user_id": "mia_7"}, '{"name": "Mia"}'),
             _t("book_reservation", {"user_id": "mia_7"}, '{"reservation_id": "R1", "user_id": "mia_7"}'),
             _t("book_reservation", {"user_id": "mia_7"}, '{"reservation_id": "R2", "user_id": "mia_7"}')]
    assert _status(tools).status != "fail"


def test_a_child_written_before_its_parent_still_fails():
    tools = [_t("add_item", {"order_id": "O9"}, '{"ok": true}'), _t("create_order", {}, '{"order_id": "O9"}')]
    assert _status(tools).status == "fail"
