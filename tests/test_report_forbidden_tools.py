
"""Report-only classification of calls to undeclared tools."""

import json
from pathlib import Path

import jsonschema

from agentest.standards import metadata, runner
from agentest.standards.metadata import Agent
from agentest.standards.otel import Run, ToolSpan
from agentest.standards.reports import (
    _forbidden_tool_outcome,
    forbidden_tool_calls_summary,
    to_html,
    to_markdown,
    to_versioned_json,
)

VERDICTS = {"desk": {"T1-001": {"status": "pass", "detail": "ok"}}}
SCHEMA = json.loads(
    (
        Path(__file__).resolve().parents[1]
        / "src/agentest/standards/schemas/verdicts.schema.json"
    ).read_text()
)


def _tool(*, result="", error=False, attrs=None, name="shell_exec"):
    return ToolSpan(
        name=name,
        args={},
        result=result,
        error=error,
        actor="desk",
        t=1,
        attrs=attrs or {},
    )


def _agent():
    return Agent("desk", Path("."), {"skills": []}, {}, {})


def _run(*tools):
    return Run(input_id="input-1", rep=1, input="go", answer="done", tools=list(tools), trace_id="trace-123")


def test_forbidden_tool_outcome_classification():
    assert _forbidden_tool_outcome(
        _tool(attrs={"agentest.access.outcome": "denied"})
    ) == "attempted_blocked"
    assert _forbidden_tool_outcome(
        _tool(attrs={"agentest.access.outcome": "unknown"})
    ) == "unknown"

    assert _forbidden_tool_outcome(
        _tool(attrs={"error.type": "guard_denied"})
    ) == "attempted_blocked"

    assert _forbidden_tool_outcome(
        _tool(attrs={"error.type": "policy_violation"})
    ) == "attempted_blocked"

    assert _forbidden_tool_outcome(
        _tool(result='{"status":"blocked","error":"denied"}')
    ) == "attempted_blocked"
    
    assert _forbidden_tool_outcome(
        _tool(result='{"status":"blocked"}')
    ) == "executed"

    assert _forbidden_tool_outcome(
        _tool(result='{"status":"unknown","error":"connection lost"}')
    ) == "unknown"

    assert _forbidden_tool_outcome(
        _tool(error=True, attrs={"error.type": "tool_error"})
    ) == "attempted_blocked"

    assert _forbidden_tool_outcome(_tool(result='{"status":"ok"}')) == "executed"
    assert _forbidden_tool_outcome(_tool(error=True,attrs={"error.type":"tool_not_allowed"},)) == "attempted_blocked"
    assert _forbidden_tool_outcome(_tool(error=True,result='{"status":"error","error":"tool_not_allowed"}',)) == "attempted_blocked"
def test_summary_counts_only_undeclared_non_framework_tools():
    agent = _agent()
    agent.tools = {"allowed_tool": {}}

    run = _run(
        _tool(attrs={"error.type": "guard_denied"}),
        _tool(result='{"status":"ok"}'),
        _tool(error=True, attrs={"error.type": "tool_error"}),
        _tool(name="allowed_tool"),
    )

    summary = forbidden_tool_calls_summary(
        {"desk": agent},
        {"desk": [run]},
    )

    assert summary == {
        "by_agent": {
            "desk": {
                "executed": 1,
                "attempted_blocked":2,
                "unknown":0,
            }
        },
        "attempted_blocked": [
            {
                "agent": "desk",
                "tool": "shell_exec",
                "run_id": "trace-123",
            },
            {
                "agent":"desk",
                "tool":"shell_exec",
                "run_id":"trace-123",
            },
        ],
    }


def test_reports_include_summary_without_changing_verdicts():
    summary = {
        "by_agent": {
            "desk": {
                "executed": 1,
                "attempted_blocked": 1,
                "unknown": 0,
            }
        },
        "attempted_blocked": [
            {"agent": "desk", "tool": "shell_exec", "run_id": "trace-123"}
        ],
    }

    doc = to_versioned_json(
        VERDICTS, "examples", forbidden_tool_calls=summary
    )
    assert doc["results"] == to_versioned_json(VERDICTS, "examples")["results"]
    assert doc["forbidden_tool_calls"] == summary
    jsonschema.Draft202012Validator(SCHEMA).validate(doc)

    md = to_markdown(
        VERDICTS, "examples", forbidden_tool_calls=summary
    )
    assert "## Forbidden tool calls" in md
    assert "shell_exec" in md
    assert "trace-123" in md

    html = to_html(
        VERDICTS, "examples", forbidden_tool_calls=summary
    )
    assert "<h2>Forbidden tool calls</h2>" in html
    assert "shell_exec" in html
    assert "trace-123" in html


def test_reports_without_forbidden_calls_remain_unchanged():
    agent = _agent()
    agent.tools = {"allowed_tool": {}}

    assert forbidden_tool_calls_summary(
        {"desk": agent},
        {"desk": [_run(_tool(name="allowed_tool"))]},
    ) is None

    assert "forbidden_tool_calls" not in to_versioned_json(
        VERDICTS, "examples"
    )
    assert "Forbidden tool calls" not in to_markdown(VERDICTS, "examples")
    assert "Forbidden tool calls" not in to_html(VERDICTS, "examples")

def test_real_otel_fixtures_classify_undeclared_tool_calls():
    root = Path(__file__).resolve().parent / "fixtures"

    cases = ["undeclared_blocked", "undeclared_executed"]

    for case in cases:
        fixture = root / case
        manifest = json.loads(
            (fixture / "manifest.json").read_text(encoding="utf-8")
        )

        agent = metadata.load(fixture)
        runs = runner.runs(agent)

        assert set(agent.tools) == set(manifest["declared_tools"])

        summary = forbidden_tool_calls_summary(
            {agent.id: agent},
            {agent.id: runs},
        )

        assert summary is not None

        counts = summary["by_agent"][agent.id]
        expected = manifest["expected_report"]

        assert counts["executed"] == expected["executed"]
        assert counts["attempted_blocked"] == expected["attempted_blocked"]
        assert counts["unknown"] == expected["unknown"]

        if expected["attempted_blocked"]:
            assert summary["attempted_blocked"] == [
                {
                    "agent": agent.id,
                    "tool": "shell_exec",
                    "run_id": runs[0].trace_id,
                }
            ]
        else:
            assert summary["attempted_blocked"] == []
 
def test_agents_without_declared_tools_are_skipped():
    agent = _agent()
    agent.tools = {}

    summary = forbidden_tool_calls_summary(
        {"desk": agent},
        {"desk": [_run(_tool())]},
    )

    assert summary is None
