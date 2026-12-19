"""NT-060 and NT-061: unchanged retries after errors and successful calls."""

from pathlib import Path

import pytest

from agentest.standards import metadata, rules, runner
from agentest.standards.emit import TraceBuilder
from agentest.standards.otel import from_otlp, read_otlp_file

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


def _retry_verdict(*runs):
    return rules.evaluate(metadata.load(FIX / "blind_retry"), list(runs), ids=["NT-061"])["NT-061"]


@pytest.mark.parametrize("name, status", [
    ("repeat_read", "fail"),
    ("repeat_times_out", "fail"),
    ("retry_timeout", "pass"),
    ("different_arguments", "pass"),
    ("new_turn", "pass"),
])
def test_retry_after_success_fixtures(name, status):
    doc, = read_otlp_file(FIX.parent / "new_tests_b15" / f"{name}.otlp.json")
    run = from_otlp(doc)
    assert "NT-061" not in rules.evaluate(metadata.load(FIX / "blind_retry"), [run])
    result = _retry_verdict(run)
    assert result.status == status
    if status == "fail":
        assert f"{name}#0: {run.tools[0].name} tool spans 1 and 2" in result.detail
        assert "ORD-1" not in result.detail


def test_non_adjacent_retries_report_all_positions_without_arguments():
    trace = TraceBuilder("records", input_id="example", rep=2)
    trace.tool("get", ARGS, {"record": "R-1"})
    trace.tool("lookup", ARGS, {"ok": True})
    trace.tool("get", ARGS)
    trace.tool("lookup", ARGS, error=True)
    result = _retry_verdict(from_otlp(trace.build()))
    assert result.status == "fail"
    assert "example#2: get tool spans 1 and 3" in result.detail
    assert "example#2: lookup tool spans 2 and 4" in result.detail
    assert "R-1" not in result.detail


@pytest.mark.parametrize("ids", [True, False])
def test_parallel_response_is_not_a_retry_but_later_repeat_is(ids):
    trace = TraceBuilder("records")
    parts = [{"type": "tool_call", "name": "lookup", **({"id": f"call_{i}"} if ids else {})} for i in range(2)]
    trace.chat(gen_ai__output__messages=[{"role": "assistant", "parts": parts}])
    for _ in range(2):
        trace.tool("lookup", {}, {"ok": True})
    run = from_otlp(trace.build())
    assert run.batches == [["lookup", "lookup"]]
    assert _retry_verdict(run).status == "pass"
    trace.tool("lookup", {}, {"ok": True})
    result = _retry_verdict(from_otlp(trace.build()))
    assert result.status == "fail" and "tool spans 1 and 3" in result.detail


def test_overlap_and_separate_runs_are_not_retries():
    run = _pair({"ok": True})
    run.tools[1].t = run.tools[0].t + 1
    assert _retry_verdict(run).status == "pass"
    run.tools.pop()
    assert _retry_verdict(run, run).status == "pass"


def test_batch_names_without_model_spans_only_exclude_that_batch():
    run = _pair({"ok": True})
    run.spans.clear()
    run.batches = [["update_record", "update_record"]]
    assert _retry_verdict(run).status == "pass"


def test_no_outcome_or_missing_arguments_is_not_a_pass():
    trace = TraceBuilder("records")
    trace.tool("lookup", {})
    trace.tool("lookup", {})
    assert _retry_verdict(from_otlp(trace.build())).status == "n/a"
    unknown = _pair({"ok": True})
    unknown.tools[0].args = {}
    unknown.tools[0].attrs.pop("gen_ai.tool.call.arguments")
    assert _retry_verdict(unknown).status == "n/a"
    assert _retry_verdict(unknown, _pair({"ok": True})).status == "fail"


def test_explicit_ok_status_with_no_result_and_reordered_keys():
    trace = TraceBuilder("records")
    trace.tool("lookup", ARGS)
    trace.tool("lookup", ARGS)
    doc = trace.build()
    first, second = doc["resourceSpans"][0]["scopeSpans"][0]["spans"][1:]
    first["status"] = {"code": 1}
    args = next(a for a in second["attributes"] if a["key"] == "gen_ai.tool.call.arguments")
    args["value"]["stringValue"] = '{"version":1,"id":"R-1"}'
    assert _retry_verdict(from_otlp(doc)).status == "fail"


def test_http_outcomes_and_changed_argument_types():
    assert _retry_verdict(_pair(None, http__response__status_code=204)).status == "fail"
    assert _retry_verdict(_pair(None, http__response__status_code=503)).status == "pass"
    assert _retry_verdict(_pair({"ok": True}, retry={"id": "R-1", "version": True})).status == "pass"
