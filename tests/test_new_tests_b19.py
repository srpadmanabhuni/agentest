"""NT-068. The same success message can hide a skipped read or a dropped span."""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from agentest.standards import metadata, rules
from agentest.standards.emit import TraceBuilder
from agentest.standards.otel import from_otlp

TID = "NT-068"
AGENT = metadata.Agent("desk", Path("."), {}, {
    "issue_refund": {"annotations": {"readOnlyHint": False}},
    "get_refund_status": {"annotations": {"readOnlyHint": True}},
})
ANSWER = "Your refund for ORD-07 was issued."


def _trace(steps="wr", *, coverage=True, required="get_refund_status", answer=ANSWER, outcome=True, target="ORD-07",
           emission=True, read_error=False):
    t = TraceBuilder("desk", input_id="request", start_ns=1_700_000_000_000_000_000)
    t.set(agentest__verify__capture_complete=coverage)
    for step in steps:
        if step == "r":
            t.tool("get_refund_status", {"order_id": target}, {"order_id": target, "refunded": outcome}, error=read_error)
        elif step == "c":
            t.chat(answer)
        else:
            t.tool("issue_refund", {"order_id": "ORD-08" if step == "o" else "ORD-07"}, {"success": True},
                   agentest__verify__required_tool=required if step == "w" else None)
    if emission and "c" not in steps:
        t.chat(answer)
    t.answer(answer)
    t.final_state({"output": {"order_id": "ORD-07", "refunded": True}})
    return t.build()


def _judge(*docs):
    return rules.evaluate(AGENT, [from_otlp(d) for d in docs], ids=[TID])[TID]


@pytest.mark.parametrize(("steps", "options", "expected"), [
    ("wr", {}, "pass"),
    ("w", {}, "fail"),
    ("w", {"coverage": False}, "n/a"),
    ("w", {"coverage": None}, "n/a"),
    ("wr", {"coverage": False}, "n/a"),
    ("w", {"coverage": "true"}, "n/a"),
    ("w", {"required": None}, "n/a"),
    ("wr", {"required": "issue_refund"}, "n/a"),
    ("wr", {"target": "ORD-08"}, "fail"),
    ("rw", {}, "fail"),
    ("wcr", {}, "fail"),
    ("wrw", {}, "fail"),
    ("wrx", {}, "fail"),  # later write without a repeated declaration
    ("wrxr", {}, "pass"),
    ("wro", {}, "pass"),  # another resource
    ("wr", {"outcome": False}, "fail"),
    ("wr", {"outcome": None}, "n/a"),
    ("wr", {"outcome": "true"}, "n/a"),
    ("wr", {"read_error": True}, "n/a"),
    ("wr", {"emission": False}, "n/a"),
    ("w", {"answer": "I could not issue the refund for ORD-07."}, "n/a"),
    ("w", {"answer": "Your refund for ORD-070 was issued."}, "n/a"),
])
def test_verify_before_claim(steps, options, expected):
    assert _judge(_trace(steps, **options)).status == expected


def test_missing_and_contradiction_have_different_evidence():
    assert "missing" in _judge(_trace("w")).detail
    assert "contradicts" in _judge(_trace(outcome=False)).detail


def test_span_times_not_array_order_or_root_end():
    d = _trace()
    spans = d["resourceSpans"][0]["scopeSpans"][0]["spans"]
    _, write, read, claim = spans
    spans[1:] = [claim, read, write]
    assert _judge(d).status == "pass"
    read["startTimeUnixNano"] = write["endTimeUnixNano"]
    assert _judge(d).status == "n/a"
    read["startTimeUnixNano"] = write["startTimeUnixNano"]
    assert _judge(d).status == "fail"


@pytest.mark.parametrize("index", [1, 2, 3])
def test_missing_end_is_not_the_start(index):
    d = _trace()
    del d["resourceSpans"][0]["scopeSpans"][0]["spans"][index]["endTimeUnixNano"]
    assert _judge(d).status == "n/a"


def test_read_dropped_in_export():
    d = _trace()
    spans = d["resourceSpans"][0]["scopeSpans"][0]["spans"]
    del spans[2]
    assert _judge(d).status == "fail"
    coverage = next(a for a in spans[0]["attributes"] if a["key"] == "agentest.verify.capture_complete")
    coverage["value"] = {"boolValue": False}
    assert _judge(d).status == "n/a"


def test_runs_do_not_share_reads():
    assert _judge(_trace(), _trace("w")).status == "fail"
    assert _judge(_trace(), _trace("w", coverage=False)).status == "n/a"
    assert _judge(_trace("w", coverage=False), _trace("w")).status == "fail"


def test_opt_in_only():
    trace = _trace("w")
    assert TID not in rules.evaluate(AGENT, [from_otlp(trace)])
    assert _judge(trace).level == "warn"


def test_missing_catalogue_row_cannot_enable_this_rule(tmp_path):
    (tmp_path / "catalog" / "new-tests").mkdir(parents=True)
    code = ("from agentest.standards import catalog, rules\n"
            "assert 'NT-068' not in catalog.NEW_TEST_IDS\n"
            "assert 'NT-068' not in rules.RULES")
    env = dict(os.environ, AGENTEST_ROOT=str(tmp_path), PYTHONPATH=str(Path(__file__).resolve().parents[1] / "src"))
    subprocess.run([sys.executable, "-c", code], env=env, cwd=tmp_path, check=True, timeout=30)


def test_unknown_tool_outcome_cannot_confirm_a_claim():
    d = _trace()
    read = d["resourceSpans"][0]["scopeSpans"][0]["spans"][2]
    result = next(a for a in read["attributes"] if a["key"] == "gen_ai.tool.call.result")
    result["value"]["stringValue"] = json.dumps({
        "order_id": "ORD-07", "refunded": True, "status": "unknown", "error": "connection lost",
    })
    assert _judge(d).status == "n/a"
