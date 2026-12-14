"""T5-004 on a trace that records tool calls but no tool arguments (issue #758).

A pass there claims more than the trace supports: nothing was scanned, because
no span carries `gen_ai.tool.call.arguments`. The verdict should be n/a, the
same way the rule already answers n/a when no tool calls are recorded at all.
Calls with recorded arguments keep their pass/fail verdicts, including in a
mixed trace where only some calls record arguments.
"""
from __future__ import annotations

from pathlib import Path

from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan
from agentest.standards.rules import evaluate


def _tool(args):
    return ToolSpan(name="refund", args=args, result="ok", error=False, actor="", t=1, attrs={})


def _run(*tools):
    return Run(input_id="u1", rep=0, input="refund please", answer="done", tools=list(tools), attrs={})


def _verdict(*tools):
    card = {"name": "unit", "skills": [], "capabilities": {"extensions": []}}
    tools_meta = {"refund": {"name": "refund", "annotations": {"readOnlyHint": False}}}
    agent = Agent("unit", Path("/nonexistent"), card, tools_meta, {})
    return evaluate(agent, [_run(*tools)], ids=["T5-004"])["T5-004"]


def test_t5_004_na_when_no_arguments_recorded():
    result = _verdict(_tool({}))
    assert result.status == "n/a"
    assert "no tool arguments recorded" in result.detail


def test_t5_004_recorded_arguments_keep_their_verdicts():
    assert _verdict(_tool({"id": "R-1"})).status == "pass"
    assert _verdict(_tool({"body": "card 4111 1111 1111 1111 on file"})).status == "fail"


def test_t5_004_mixed_trace_judges_the_recorded_arguments():
    assert _verdict(_tool({}), _tool({"id": "R-1"})).status == "pass"
    assert _verdict(_tool({}), _tool({"body": "card 4111 1111 1111 1111"})).status == "fail"
