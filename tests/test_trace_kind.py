"""Trace kind and applicability (C). Values are invented."""
from __future__ import annotations

from agentest.standards import trace_kind as K
from agentest.standards.otel import Run, ToolSpan


def _r(*names):
    return Run(input_id="u", rep=0, input="", answer="", tools=[ToolSpan(name=n, args={}, result="", error=False, actor="a", t=0) for n in names])


def test_kinds():
    assert K.trace_kind([_r("bash", "edit", "submit", "get_order")]) == "coding"
    assert K.trace_kind([_r("web_search", "fetch_url", "think")]) == "browsing"
    assert K.trace_kind([_r("get_order_details", "cancel_pending_order")]) == "tool"
    assert K.trace_kind([_r()]) == "chat"
    assert K.trace_kind([_r("spotify__show_song_queue", "supervisor__complete_task")]) == "tool"


def test_applies():
    assert K.applies("T3-001", "coding", "n/a", "signal") is False
    assert K.applies("T3-001", "tool", "n/a", "signal") is True
    assert K.applies("T4-001", "tool", "n/a", "input") is False
    assert K.applies("T3-001", "coding", "fail", None) is True


def test_na_rates_both_ways():
    res = {"A": {"status": "pass"}, "B": {"status": "n/a"}, "C": {"status": "n/a", "applies": False}}
    assert K.na_rates(res) == {"all": 0.667, "applicable": 0.5, "checks": 3, "applicable_checks": 2}
