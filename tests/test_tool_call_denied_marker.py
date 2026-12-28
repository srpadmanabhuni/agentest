"""The optional ``gen_ai.tool.call.denied`` tool-span attribute (issue #1324)."""

from __future__ import annotations

import pytest

from agentest.standards.otel import ToolSpan
from agentest.standards.rules import _blocked_before_host, _denied_step, _step_ok


def _span(error: bool, result: str = "", **attrs) -> ToolSpan:
    return ToolSpan("refund", {}, result, error, "agent", 0, attrs=attrs)


def _marked(value, error: bool = True, result: str = "", error_type: str | None = None) -> ToolSpan:
    attrs = {"gen_ai.tool.call.denied": value}
    if error_type:
        attrs["error.type"] = error_type
    span = _span(error, result)
    span.attrs = attrs
    return span


def test_true_is_a_denial_without_any_other_evidence():
    span = _marked(True)
    assert _denied_step(span)
    assert _blocked_before_host(span)


def test_true_means_the_step_did_not_succeed_even_without_error_status():
    assert not _step_ok(_marked(True, error=False, result='{"status": "ok"}'))


def test_false_overrides_denial_text_and_error_type():
    span = _marked(False, result="permission denied", error_type="guard_denied")
    assert not _denied_step(span)
    assert not _blocked_before_host(span)
    assert not _step_ok(span)  # still a failed step


@pytest.mark.parametrize("span", [_span(True), _span(True, **{"error.type": "timeout"})])
def test_error_alone_is_not_a_denial(span):
    assert not _denied_step(span)


@pytest.mark.parametrize("value", [None, "true", 1])
def test_non_boolean_marker_is_unknown(value):
    assert not _denied_step(_marked(value))
    assert _denied_step(_marked(value, error_type="guard_denied"))
