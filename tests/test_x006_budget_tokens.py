"""X-006 counts outputs plus the largest single input, not the sum of every input. Values are invented."""
from __future__ import annotations

from agentest.standards.otel import Run, budget_tokens, usage_tokens


def _run(calls):
    spans = [{"attrs": {}, "parent": None, "id": "r"}] + [
        {"attrs": {"gen_ai.usage.input_tokens": i, "gen_ai.usage.output_tokens": o}, "parent": "r", "id": f"c{n}"}
        for n, (i, o) in enumerate(calls)]
    r = Run(input_id="u1", rep=0, input="", answer="")
    r.spans = spans
    return r


def test_growing_context_is_counted_once():
    r = _run([(10_000, 200), (10_400, 200), (10_800, 300)])
    assert budget_tokens(r) == 10_800 + 700
    assert usage_tokens(r) == 31_200 + 700  # the old sum, still used for cost reporting (NT-002)


def test_no_usage_is_none():
    assert budget_tokens(_run([])) is None
