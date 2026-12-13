"""X-022 reads write tools from a declaration file, not only tools.json. Values are invented."""
from __future__ import annotations

from pathlib import Path

from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan


def _t(name, args, result="ok"):
    return ToolSpan(name=name, args=args, result=result, error=False, actor="agent", t=0)


def test_declared_only_in_agentest_yaml_is_judged():
    a = Agent("use-case", Path("."), {"skills": []}, {}, {})
    a.declaration = {"tools": {"edit": {"destructive": True}, "submit": {"read_only": True}}}
    a.tools = {}
    r = Run(input_id="u1", rep=0, input="fix the bug", answer="I have fixed the bug.", tools=[_t("submit", {})])
    v = rules.evaluate(a, [r], ids=["X-022"])["X-022"]
    assert v.status in ("pass", "fail")
