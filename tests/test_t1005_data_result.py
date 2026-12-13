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
    assert not rules._data_result(_t("Error: Validation error. Reason: pinned"))
    assert not rules._data_result(_t(""))
