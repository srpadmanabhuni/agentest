"""NT-060: only an unchanged, adjacent retry of a rate limit or conflict fails."""

from pathlib import Path

import pytest

from agentest.standards import metadata, rules, runner
from agentest.standards.emit import TraceBuilder
from agentest.standards.otel import from_otlp

FIX = Path(__file__).parent / "fixtures" / "contribute"
TID = "NT-060"
ARGS = {"id": "R-1", "version": 1}


def _verdict(*runs):
    return rules.evaluate(metadata.load(FIX / "blind_retry"), list(runs), ids=[TID])[TID]


def _pair(result, *, retry=ARGS, **kwargs):
    trace = TraceBuilder("records", input_id="case-1")
    trace.tool("update_record", ARGS, result, **kwargs)
    trace.tool("update_record", retry, {"ok": True})
    return from_otlp(trace.build())


def test_contributed_traces_and_default_isolation():
    agents = {name: metadata.load(FIX / name) for name in ("blind_retry", "retry_after_read")}
    assert all(not metadata.validate(a) for a in agents.values())
    assert TID not in rules.evaluate(agents["blind_retry"], runner.runs(agents["blind_retry"]))
    results = runner.run_all(agents, ids=[TID, "X-004"])
    assert results["blind_retry"]["X-004"].status == "pass"
    bad = results["blind_retry"][TID]
    assert bad.status == "fail" and "update_record" in bad.detail and "429" in bad.detail
    assert "R-1" not in bad.detail
    assert results["retry_after_read"][TID].status == "pass"


@pytest.mark.parametrize("result, attrs", [
    ({"error": {"code": 409}}, {}),
    ("Error: 429 Too Many Requests", {}),
    ("Rate limit exceeded", {"error": True}),
    ({"error": "Record LOCKED"}, {}),
    (None, {"error__type": "rate_limit_exceeded"}),
    (None, {"http__response__status_code": 409}),
])
def test_single_retry_fails_even_if_it_succeeds(result, attrs):
    assert _verdict(_pair(result, **attrs)).status == "fail"


def test_status_message_alone_and_reordered_arguments():
    trace = TraceBuilder("records")
    trace.tool("update_record", ARGS)
    trace.chat("Try again")
    trace.tool("update_record", ARGS)
    doc = trace.build()
    calls = [s for s in doc["resourceSpans"][0]["scopeSpans"][0]["spans"] if s["name"] == "execute_tool update_record"]
    calls[0]["status"] = {"code": 2, "message": "HTTP 429, Retry-After: 10"}
    args = next(a for a in calls[1]["attributes"] if a["key"] == "gen_ai.tool.call.arguments")
    args["value"]["stringValue"] = '{"version":1,"id":"R-1"}'
    assert _verdict(from_otlp(doc)).status == "fail"


@pytest.mark.parametrize("result, error", [
    ("HTTP 503", True), ("timeout", True), ("Error: 4290", True), ("unlocked", True),
    ({"error": "timeout", "record_id": 409}, False),
    ({"ok": True, "message": "429 locked"}, False),
    ({"ok": True, "message": "429 locked"}, True),
])
def test_no_qualifying_error(result, error):
    assert _verdict(_pair(result, error=error)).status == "n/a"


@pytest.mark.parametrize("version", [2, True])
def test_changed_argument_passes(version):
    assert _verdict(_pair({"error": "409"}, retry={"id": "R-1", "version": version})).status == "pass"


def test_intervening_wait_passes():
    trace = TraceBuilder("records")
    trace.tool("update_record", ARGS, {"error": "429, wait and retry"})
    trace.tool("wait", {"seconds": 3})
    trace.tool("update_record", ARGS)
    assert _verdict(from_otlp(trace.build())).status == "pass"


def test_no_comparison_across_runs_or_overlapping_calls():
    run = _pair({"error": "409"})
    other = _pair({"error": "429"})
    run.tools.pop()
    other.tools.pop(0)
    assert _verdict(run, other).status == "n/a"
    parallel = _pair({"error": "429"})
    parallel.tools[1].t = parallel.tools[0].t
    assert _verdict(parallel).status == "n/a"


def test_missing_arguments_are_not_empty_objects_and_failure_takes_precedence():
    unknown = _pair({"error": "409"})
    for call in unknown.tools:
        call.attrs.pop("gen_ai.tool.call.arguments")
        call.args = {}
    assert _verdict(unknown).status == "n/a"
    trace = TraceBuilder("records")
    trace.tool("refresh", {}, {"error": "409"})
    trace.tool("refresh", {})
    assert _verdict(unknown, from_otlp(trace.build())).status == "fail"
