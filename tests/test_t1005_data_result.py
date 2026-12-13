"""A step marked failed that returned well-formed data is not a failed step. Values are invented."""
from __future__ import annotations

from agentest.standards import rules
from agentest.standards.otel import ToolSpan


def _t(result):
    return ToolSpan(name="search_notes", args={}, result=result, error=True, actor="a", t=0)


def test_data_results():
    assert rules._data_result(_t("[]"))
    assert rules._data_result(_t('[{"note_id": 1}]'))
    assert rules._data_result(_t('{"note_id": 1, "title": "x"}'))
    assert not rules._data_result(_t('{"error": "bad input"}'))
    assert not rules._data_result(_t('{"status": "failed"}'))
    assert not rules._data_result(_t('{"message": "Error: payment card is required."}'))
    assert not rules._data_result(_t("Error: Validation error. Reason: pinned"))
    assert not rules._data_result(_t(""))


def test_a_later_call_that_returned_data_recovers_an_earlier_error():
    from agentest.standards.otel import Run
    bad = ToolSpan(name="search_notes", args={"q": "x"}, result="Error: Validation error.", error=True, actor="a", t=0)
    r = Run(input_id="u", rep=0, input="", answer="", tools=[bad, _t("[]")])
    r.tools[1].args = {"q": "x"}
    assert rules._unrecovered_steps(r) == []
