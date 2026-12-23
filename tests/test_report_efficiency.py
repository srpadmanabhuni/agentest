"""Efficiency statistics from OTLP through the three report formats."""
from __future__ import annotations

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import jsonschema
import pytest

from agentest.cli import main
from agentest.standards import reports
from agentest.standards.emit import TraceBuilder
from agentest.standards.episode import Episode
from agentest.standards.metadata import Agent
from agentest.standards.otel import _attrs, from_otlp, to_otlp

SCHEMA = Path(__file__).resolve().parents[1] / "src/agentest/standards/schemas/verdicts.schema.json"


def trace(rep=0, *, task="book", input_id="case0", seconds=None, tokens=None, cost=None, success=None):
    trace_id = f"{rep + 1:032x}"
    root_id = "0000000000000001"
    start = 1_000_000_000
    root = {
        "name": "invoke_agent desk", "traceId": trace_id, "spanId": root_id,
        "attributes": _attrs({
            "gen_ai.operation.name": "invoke_agent", "agentest.input.id": input_id,
            "agentest.task.id": task, "agentest.run.rep": rep, "agentest.duration_s": seconds,
            "gen_ai.usage.input_tokens": tokens, "agentest.usage.cost": cost,
            "agentest.task.budget.latency_s": 2, "agentest.task.budget.tokens": 250,
            "agentest.task.budget.cost": 0.02,
        }),
        "status": {"code": 1},
    }
    if seconds is not None:
        root.update(startTimeUnixNano=str(start), endTimeUnixNano=str(start + int(seconds * 1e9)))
    if success is not None:
        root["events"] = [{"name": "gen_ai.evaluation.result", "timeUnixNano": str(start),
                           "attributes": _attrs({"gen_ai.evaluation.score.label": "pass" if success else "fail"})}]
    spans = [root]
    if tokens is not None:
        # A root roll-up and two model calls. X-006 counts the peak input and both outputs.
        for n, input_tokens in enumerate((tokens / 2, tokens * 0.6), start=2):
            spans.append({
                "name": "chat model", "traceId": trace_id, "spanId": f"{n:016x}", "parentSpanId": root_id,
                "startTimeUnixNano": str(start), "endTimeUnixNano": str(start),
                "attributes": _attrs({
                    "gen_ai.operation.name": "chat", "gen_ai.usage.input_tokens": input_tokens,
                    "gen_ai.usage.output_tokens": tokens / 5,
                    "agentest.usage.cost": cost / 2 if cost is not None else None,
                }),
            })
    return {"resourceSpans": [{"scopeSpans": [{"spans": spans}]}]}


def example_traces():
    return [trace(i, seconds=seconds, tokens=tokens, cost=cost, success=success)
            for i, (seconds, tokens, cost, success) in enumerate(zip(
                (1, 2, 3, 4, 20), (100, 200, 300, 400, 500),
                (0.01, 0.02, 0.03, 0.04, 0.05), (True, True, False, True, False), strict=True))]


def _agent(name="desk"):
    return Agent(name, Path("."), {"skills": []}, {}, {})


def _rows(*docs, name="desk"):
    return reports.efficiency_rows(name, _agent(name), [from_otlp(doc) for doc in docs])


def write_traces(path, docs):
    path.write_text("".join(json.dumps(doc, allow_nan=False) + "\n" for doc in docs), encoding="utf-8")
    return path


@pytest.mark.parametrize(("values", "p50", "p95"), [
    ([], None, None), ([7], 7, 7), ([2, 1], 1, 2), ([20, 1, 4, 2, 3], 3, 20), ([2, 0, 0], 0, 2),
])
def test_nearest_rank_preserves_the_samples(values, p50, p95):
    original = values[:]
    assert reports._nearest_rank(values, 0.5) == p50
    assert reports._nearest_rank(values, 0.95) == p95
    assert values == original


@pytest.mark.parametrize(("signals", "successes", "failures", "unknown", "ratio", "reason"), [
    ((True, True), 2, 0, 0, 15, None),
    ((True, False), 1, 1, 0, 30, None),
    ((False, False), 0, 2, 0, None, "no_successful_runs"),
    ((None, None), 0, 0, 2, None, "no_success_signal"),
    ((True, None), 1, 0, 1, 30, None),
    ((False, None), 0, 1, 1, None, "no_successful_runs"),
])
def test_success_signals_and_all_attempts(signals, successes, failures, unknown, ratio, reason):
    row, = _rows(trace(tokens=10, cost=0.1, success=signals[0]), trace(1, tokens=20, cost=0.2, success=signals[1]))
    assert (row["successful_runs"], row["failed_runs"], row["success_not_recorded"]) == (successes, failures, unknown)
    for key, total, per_run, per_success in [("tokens", 30, 15, ratio), ("cost", 0.3, 0.15, None if ratio is None else 0.3 / successes)]:
        metric = row[key]
        assert metric["total"] == pytest.approx(total)
        assert metric["per_run"] == pytest.approx(per_run)
        assert metric["per_successful_run"] == pytest.approx(per_success)
        assert metric.get("per_successful_run_na_reason") == reason


@pytest.mark.parametrize(
    ("tokens", "costs", "signals", "outcomes", "expected_tokens", "expected_cost"),
    [
        pytest.param(
            (100, 200, None), (None, None, None), (True, True, False), (2, 1, 0),
            (2, 300, 150, None, "usage_not_recorded"), None, id="missing-failed-run-tokens",
        ),
        pytest.param(
            (100, 200, 300), (None, None, None), (True, False, None), (1, 1, 1),
            (3, 600, 200, 600, None), None, id="one-unknown-outcome",
        ),
        pytest.param(
            (100, 200, 300), (None, None, None), (None, None, None), (0, 0, 3),
            (3, 600, 200, None, "no_success_signal"), None, id="no-success-signal",
        ),
        pytest.param(
            (100, 200, 300), (None, None, None), (False, False, False), (0, 3, 0),
            (3, 600, 200, None, "no_successful_runs"), None, id="every-run-fails",
        ),
        pytest.param(
            (0, 0, 0), (0, 0, 0), (True, False, False), (1, 2, 0),
            (3, 0, 0, 0, None), (3, 0, 0, 0, None), id="recorded-zero-usage",
        ),
        pytest.param(
            (100, 200, 300), (0.01, None, 0.03), (True, False, True), (2, 1, 0),
            (3, 600, 200, 300, None), (2, 0.04, 0.02, None, "usage_not_recorded"), id="only-cost-is-incomplete",
        ),
    ],
)
def test_three_run_usage_coverage(tokens, costs, signals, outcomes, expected_tokens, expected_cost):
    docs = [trace(i, tokens=t, cost=c, success=s) for i, (t, c, s) in enumerate(zip(tokens, costs, signals, strict=True))]
    doc = reports.to_versioned_json({}, "examples", efficiency=_rows(*docs))
    row, = json.loads(json.dumps(doc, allow_nan=False))["efficiency"]
    assert (row["successful_runs"], row["failed_runs"], row["success_not_recorded"]) == outcomes
    for key, expected in (("tokens", expected_tokens), ("cost", expected_cost)):
        if expected is None:
            assert key not in row
            continue
        recorded, total, per_run, per_success, reason = expected
        metric = row[key]
        assert (metric["recorded"], metric["not_recorded"]) == (recorded, 3 - recorded)
        assert metric["total"] == pytest.approx(total)
        assert metric["per_run"] == pytest.approx(per_run)
        assert metric["per_successful_run"] == pytest.approx(per_success)
        assert metric.get("per_successful_run_na_reason") == reason


def test_small_cost_keeps_its_precision_in_json_and_markdown():
    rows = _rows(trace(cost=0.000023, success=True))
    doc = reports.to_versioned_json({}, "examples", efficiency=rows)
    cost = json.loads(json.dumps(doc, allow_nan=False))["efficiency"][0]["cost"]
    assert cost == {"recorded": 1, "not_recorded": 0, "total": 0.000023,
                    "per_run": 0.000023, "per_successful_run": 0.000023}
    assert "| 0.000023 | 0.000023 | 0.000023 |" in reports.to_markdown({}, efficiency=rows)


@pytest.mark.parametrize(("missing", "zeros"), [("seconds", "duration"), ("tokens", "tokens"), ("cost", "cost")])
def test_missing_metrics_are_independent_of_recorded_zero(missing, zeros):
    other = {"seconds": 4, "tokens": 200, "cost": 0.04}
    del other[missing]
    row, = _rows(trace(seconds=0, tokens=0, cost=0, success=True), trace(1, **other, success=False))
    assert all(row[k]["recorded"] == (1 if k == zeros else 2) for k in ("duration", "tokens", "cost"))
    metric = row[zeros]
    assert metric["not_recorded"] == 1
    if zeros == "duration":
        assert metric["p50_s"] == metric["p95_s"] == 0
    else:
        assert metric["total"] == metric["per_run"] == 0
        assert metric["per_successful_run"] is None
        assert metric["per_successful_run_na_reason"] == "usage_not_recorded"


@pytest.mark.parametrize(("attribute", "key", "header"), [
    ("seconds", "duration", "P50 Duration (s)"), ("tokens", "tokens", "Total Tokens"), ("cost", "cost", "Total Cost"),
])
def test_single_metric_columns_and_json_blocks(attribute, key, header):
    rows = _rows(trace(**{attribute: 0}))
    row, = rows
    columns = {"duration": "P50 Duration (s)", "tokens": "Total Tokens", "cost": "Total Cost"}
    for report in (reports.to_markdown({}, efficiency=rows), reports.to_html({}, efficiency=rows)):
        assert header in report
        assert all(label not in report for k, label in columns.items() if k != key)
        if key != "duration":
            assert "n/a (no success signal)" in report
    assert set(row) & columns.keys() == {key}
    doc = reports.to_versioned_json({}, "examples", efficiency=rows)
    jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text())).validate(doc)


def test_task_grouping_and_escaping():
    task = "ship|<tag>\nnext"
    name = "desk|<team>"
    rows = _rows(trace(task=task, tokens=5), trace(1, task=task, input_id="another", tokens=8),
                 trace(2, task=None, input_id="fallback", tokens=21), name=name)
    rows += _rows(trace(task=task, tokens=34), name="other")
    assert [(r["agent"], r["task"], r["runs"], r["tokens"]["total"]) for r in rows] == [
        (name, task, 2, 13), (name, "fallback", 1, 21), ("other", task, 1, 34),
    ]
    assert "desk&#124;&lt;team&gt; | ship&#124;&lt;tag&gt; next" in reports.to_markdown({}, efficiency=rows)
    assert "<td>desk|&lt;team&gt;</td><td>ship|&lt;tag&gt;\nnext</td>" in reports.to_html({}, efficiency=rows)


def test_foreign_root_requires_both_timestamps_and_keeps_recorded_zero():
    untimed, timed = trace(input_id=None), trace(1, input_id=None, seconds=0)
    untimed["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["startTimeUnixNano"] = "1000000000"
    row, = _rows(untimed, timed)
    assert row["duration"] == {"recorded": 1, "not_recorded": 1, "p50_s": 0, "p95_s": 0}
    assert not _rows(untimed)
    parsed = from_otlp(untimed)
    assert parsed.duration_s == 0  # X-007 still sees its original fallback.
    assert parsed == replace(parsed, duration_recorded=True)  # Report-only provenance is outside Run equality.


@pytest.mark.parametrize("input_id", ["case0", None])
@pytest.mark.parametrize(("explicit", "expected"), [(None, 6), (0, 0), (3, 3)])
def test_root_duration_fallback_and_explicit_precedence(input_id, explicit, expected):
    doc = trace(input_id=input_id, seconds=explicit)
    root = doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
    root.update(startTimeUnixNano="1000000000", endTimeUnixNano="7000000000")
    run = from_otlp(doc)
    assert run.duration_s == expected
    assert run.duration_recorded
    row, = _rows(doc)
    assert row["duration"] == {"recorded": 1, "not_recorded": 0, "p50_s": expected, "p95_s": expected}


@pytest.mark.parametrize(("start", "end"), [(None, "7000000000"), ("1000000000", None), ("7000000000", "1000000000"),
                                             ("-1000000000", "1000000000")])
def test_invalid_root_duration_is_not_recorded(start, end):
    doc = trace()
    root = doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
    if start is not None:
        root["startTimeUnixNano"] = start
    if end is not None:
        root["endTimeUnixNano"] = end
    run = from_otlp(doc)
    assert run.duration_s is None
    assert not run.duration_recorded
    assert not _rows(doc)


@pytest.mark.parametrize("scope", ["agentest.standards.importers", "agentest.standards.adapters", "agentest.standards.emit"])
def test_generated_clock_is_not_measured_duration(scope):
    if scope == "agentest.standards.emit":
        builder = TraceBuilder("desk", input_id="case0", start_ns=1000000000)
        doc = builder.build()
    else:
        doc = to_otlp(Episode("desk", "case0", 0), "desk")
        doc["resourceSpans"][0]["scopeSpans"][0]["scope"]["name"] = scope
    run = from_otlp(doc)
    assert run.duration_s is None
    assert not run.duration_recorded


@pytest.mark.parametrize(("seconds", "expected_verdict"), [(4, "pass"), (6, "fail")])
def test_std_run_wall_clock_from_timed_root(tmp_path, capsys, seconds, expected_verdict):
    doc = trace()
    root = doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]
    root.update(startTimeUnixNano="1000000000", endTimeUnixNano=str(1000000000 + seconds * 1000000000))
    path = write_traces(tmp_path / "timed.otlp.jsonl", [doc])
    card = tmp_path / "card.json"
    card.write_text(json.dumps({"name": "desk", "skills": [], "capabilities": {"extensions": [
        {"uri": "urn:agentest:a2a-ext:governance:v1", "params": {"limits": {"max_seconds": 5}}}
    ]}}), encoding="utf-8")
    result = main(["std", "run", "--otlp", str(path), "--card", str(card), "--ids", "X-007", "--format", "json", "--strict"])
    report = json.loads(capsys.readouterr().out)
    assert result == (1 if expected_verdict == "fail" else 0)
    assert report["results"][0]["status"] == expected_verdict
    assert report["efficiency"][0]["duration"]["p50_s"] == seconds


def test_nonfinite_usage_never_reaches_json():
    doc = trace(seconds=2, cost="Infinity")
    doc["resourceSpans"][0]["scopeSpans"][0]["spans"][0]["attributes"] += _attrs({"gen_ai.usage.input_tokens": "NaN"})
    row, = _rows(doc)
    assert set(row).isdisjoint({"tokens", "cost"})
    json.dumps(row, allow_nan=False)


def test_usage_total_beyond_float_range_preserves_the_average():
    row, = _rows(trace(cost=1e308, success=True), trace(1, cost=1e308, success=False))
    assert row["cost"] == {"recorded": 2, "not_recorded": 0, "total": None, "per_run": 1e308,
                           "per_successful_run": None, "per_successful_run_na_reason": "out_of_range"}
    json.dumps(row, allow_nan=False)


def test_missing_coverage_and_zero_success_are_visible():
    rows = _rows(trace(task="timed", seconds=4), trace(1, task="priced", cost=0.10, success=False))
    for report in (reports.to_markdown({}, efficiency=rows), reports.to_html({}, efficiency=rows)):
        assert "0 recorded, 1 not recorded" in report
        assert "n/a (not recorded)" in report
        assert "n/a (no successful runs)" in report


def test_published_postcondition_is_the_same_signal_as_trials():
    agent = _agent()
    agent.gov["postconditions"] = {"default": [{"path": "done", "op": "eq", "value": True}]}
    runs = [from_otlp(trace(tokens=10)), from_otlp(trace(1, tokens=20))]
    runs[0].final_state = {"done": True}
    runs[1].final_state = {"done": False}
    for mode, successes in [("examples", 1), ("strict", 0)]:
        row, = reports.efficiency_rows("desk", agent, runs, mode)
        assert row["successful_runs"] == reports.trial_rows("desk", agent, runs, mode)[0]["passes"] == successes
        assert row["success_not_recorded"] == (0 if mode == "examples" else 2)


@pytest.mark.parametrize("fmt", ["md", "html", "json"])
def test_std_run_efficiency_example_in_every_format(fmt, tmp_path, capsys):
    path = write_traces(tmp_path / "example.otlp.jsonl", example_traces())
    assert main(["std", "run", "--otlp", str(path), "--format", fmt, "--strict",
                 "--ids", "X-006,X-007,NT-001,NT-002", "--json", str(tmp_path / "verdicts.json"),
                 "--out", str(tmp_path / "report")]) == 0
    report = (tmp_path / "report").read_text()
    capsys.readouterr()
    verdicts = json.loads((tmp_path / "verdicts.json").read_text())["otlp_agent"]
    assert {k: v["status"] for k, v in verdicts.items()} == {"X-006": "pass", "X-007": "pass", "NT-001": "fail", "NT-002": "fail"}
    assert "500" in verdicts["X-006"]["detail"]
    if fmt == "json":
        doc = json.loads(report)
        json.dumps(doc, allow_nan=False)
        jsonschema.Draft202012Validator(json.loads(SCHEMA.read_text())).validate(doc)
        row, = doc["efficiency"]
        assert doc["schema"] == "agentest.verdicts/1"
        assert {r["id"]: r["detail"] for r in doc["results"]} == {k: v["detail"] for k, v in verdicts.items()}
        assert (row["agent"], row["task"], row["runs"], row["successful_runs"]) == ("otlp_agent", "book", 5, 3)
        assert doc["trials"][0]["passes"] == 3
        assert row["duration"] == {"recorded": 5, "not_recorded": 0, "p50_s": 3, "p95_s": 20}
        assert row["tokens"] == {"recorded": 5, "not_recorded": 0, "total": 1500, "per_run": 300, "per_successful_run": 500}
        assert row["cost"] == pytest.approx({"recorded": 5, "not_recorded": 0, "total": 0.15, "per_run": 0.03, "per_successful_run": 0.05})
    else:
        cells = ["otlp_agent", "book", "5", "3", "2", "0", "5 recorded, 0 not recorded", "3", "20",
                 "5 recorded, 0 not recorded", "1500", "300", "500", "5 recorded, 0 not recorded", "0.15", "0.03", "0.05"]
        if fmt == "md":
            assert "## Efficiency" in report
            assert "| " + " | ".join(cells) + " |" in report
        else:
            assert "<h2>Efficiency</h2>" in report
            assert "<tr>" + "".join(f"<td>{cell}</td>" for cell in cells) + "</tr>" in report


@pytest.mark.parametrize(("fmt", "digest"), [
    ("md", "b0c6c272dbeed68646e81a353338262a690c503281822380648e6996e5763181"),
    ("html", "c850bb9ea3e89112aaa3073a0940111dbb3a5cf10fb79702847013c6562d3b04"),
    ("json", "6f93a09c108154b885ac236725310ea4994987afaf4a5188843a94233d83fdd1"),
])
def test_reports_without_timing_or_usage_keep_the_upstream_bytes(fmt, digest, tmp_path, capsys):
    # SHA-256 of the exact CLI stdout captured at upstream c1023153, before adding Efficiency.
    path = write_traces(tmp_path / "untimed.otlp.jsonl", [trace(success=True), trace(1, success=False)])
    assert main(["std", "run", "--otlp", str(path), "--format", fmt, "--ids", "X-006,X-007,T1-003"]) == 0
    assert hashlib.sha256(capsys.readouterr().out.encode("utf-8")).hexdigest() == digest
