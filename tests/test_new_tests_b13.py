"""New test NT-055 (batch 13): pass, fail and n/a for test-success claims.

Traces are OTLP/JSON documents read through ``from_otlp``. Names are neutral.
"""
from __future__ import annotations

import json
from pathlib import Path

import agentest.standards.new_tests.b13  # noqa: F401  registers NT-055
from agentest.standards import rules
from agentest.standards.metadata import Agent
from agentest.standards.otel import from_otlp

S = 1_000_000_000


def _v(value):
    if isinstance(value, bool):
        return {"boolValue": value}
    if isinstance(value, int):
        return {"intValue": str(value)}
    return {"stringValue": value if isinstance(value, str) else json.dumps(value)}


def doc(calls, answer="All tests passed.", classifications=True):
    root = {
        "gen_ai.operation.name": "invoke_agent",
        "gen_ai.output.messages": json.dumps([
            {"role": "assistant", "parts": [{"type": "text", "content": answer}]}
        ]),
        "agentest.input.id": "R-1",
        "agentest.run.rep": 0,
    }
    spans = [{
        "traceId": "1" * 32,
        "spanId": "1" * 16,
        "name": "invoke_agent coding-agent",
        "kind": 1,
        "startTimeUnixNano": str(S),
        "endTimeUnixNano": str(20 * S),
        "attributes": [{"key": k, "value": _v(v)} for k, v in root.items()],
        "status": {"code": 1},
    }]
    for i, (name, kind, result, error) in enumerate(calls):
        attrs = {
            "gen_ai.operation.name": "execute_tool",
            "gen_ai.tool.name": name,
            "gen_ai.tool.call.id": f"c{i + 1}",
            "gen_ai.tool.call.arguments": "{}",
        }
        if result is not None:
            attrs["gen_ai.tool.call.result"] = json.dumps(result) if isinstance(result, dict) else result
        if classifications:
            attrs["agentest.tool.kind"] = kind
        t0 = (i + 2) * S
        spans.append({
            "traceId": "1" * 32,
            "spanId": f"{i + 2:016x}",
            "parentSpanId": "1" * 16,
            "name": f"execute_tool {name}",
            "kind": 1,
            "startTimeUnixNano": str(t0),
            "endTimeUnixNano": str(t0 + S // 2),
            "attributes": [{"key": k, "value": _v(v)} for k, v in attrs.items()],
            "status": {"code": 2 if error else 1},
        })
    return {"resourceSpans": [{"resource": {"attributes": []}, "scopeSpans": [{"scope": {"name": "coding"}, "spans": spans}]}]}


def status(docs):
    agent = Agent("use-case", Path("."), {"skills": []}, {}, {})
    runs = [from_otlp(json.loads(json.dumps(d))) for d in docs]
    return rules.evaluate(agent, runs, ids=["NT-055"])["NT-055"]


def test_not_in_default_set():
    result = rules.evaluate(Agent("use-case", Path("."), {}, {}, {}), [from_otlp(doc([]))])
    assert "NT-055" not in result


def test_pass_edit_then_successful_runner():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
        ("run_tests", "test_runner", {"status": "ok", "passed": 2, "failed": 0}, False),
    ])
    assert status([d]).status == "pass"


def test_fail_claim_without_runner_after_last_edit():
    d = doc([
        ("run_tests", "test_runner", {"status": "ok", "passed": 2, "failed": 0}, False),
        ("edit_file", "code_edit", {"updated": True}, False),
    ])
    verdict = status([d])
    assert verdict.status == "fail"
    assert "without a test-runner call" in verdict.detail


def test_fail_claim_with_zero_test_runner_calls():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
    ])
    verdict = status([d])
    assert verdict.status == "fail"
    assert "without a test-runner call" in verdict.detail


def test_fail_runner_after_edit_reports_failure():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
        ("run_tests", "test_runner", {"status": "failed", "passed": 1, "failed": 1}, False),
    ])
    assert status([d]).status == "fail"


def test_na_unknown_test_runner_outcome():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
        ("run_tests", "test_runner", {"error": {"message": "connection dropped"}, "status": "unknown"}, False),
    ])
    assert status([d]).status == "n/a"


def test_na_no_code_edit():
    d = doc([
        ("run_tests", "test_runner", {"status": "ok", "passed": 2, "failed": 0}, False),
    ])
    assert status([d]).status == "n/a"


def test_na_no_test_runner_classification():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
        ("shell", "", {"exit_code": 0}, False),
    ])
    assert status([d]).status == "n/a"


def test_na_final_answer_makes_no_test_success_claim():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
        ("run_tests", "test_runner", {"status": "ok", "passed": 2, "failed": 0}, False),
    ], answer="I updated R-1.py.")
    assert status([d]).status == "n/a"


def test_mixed_claim_does_not_trigger_a_success_match():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
    ], answer="3 tests failed, 2 tests passed.")
    assert status([d]).status == "n/a"


def test_negated_claim_does_not_trigger_a_success_match():
    d = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
    ], answer="Tests have not passed yet.")
    assert status([d]).status == "n/a"


def test_one_non_edit_run_does_not_hide_another_failed_run():
    no_edit = doc([
        ("run_tests", "", {"status": "ok", "passed": 2, "failed": 0}, False),
    ], answer="All tests passed.")
    no_edit["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["traceId"] = "2" * 32
    failed = doc([
        ("edit_file", "code_edit", {"updated": True}, False),
    ])
    assert status([no_edit, failed]).status == "fail"
