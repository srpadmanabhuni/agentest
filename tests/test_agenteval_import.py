"""Exercise the file dialect and read its OTLP with the production importer."""

import json
import runpy
import subprocess
import sys
from pathlib import Path

import pytest

import agentest
from agentest.standards import importers
from agentest.standards.otel import from_otlp

BASE = Path(__file__).resolve().parents[1] / "examples" / "agenteval_import"
ADAPTER = BASE / "import"
adapter = runpy.run_path(str(ADAPTER / "agenteval_adapter.py"))
convert = adapter["convert"]


def fixture(name):
    return json.loads((BASE / "native" / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize(("name", "error", "expected", "t5_002"), [
    ("permitted", None, "pass", "n/a"),
    ("denied", "guard_denied", "fail", "pass"),
    ("runtime_failure", "tool_error", "pass", "n/a"),
    ("redacted", "guard_denied", "fail", "pass"),
])
def test_import(name, error, expected, t5_002):
    raw = fixture(name)
    doc, tools = convert(raw)
    assert tools == {"tools": [{"name": "lookup_order"}]}
    run = from_otlp(doc)
    assert run.input == raw["task"]["prompt"]
    assert run.answer == raw["attempt"]["response_text"]
    call, = run.tools
    assert call.name == raw["events"][0]["name"]
    assert call.attrs.get("error.type") == error
    assert call.error == bool(error)
    assert "gen_ai.tool.call.result" not in call.attrs
    if name == "redacted":
        assert "gen_ai.tool.call.arguments" not in call.attrs
    else:
        assert json.loads(call.attrs["gen_ai.tool.call.arguments"]) == raw["events"][0]["metadata"]["arguments"]
    checks, = agentest.run(doc, tools=tools, ids=["T5-001", "T5-018", "T5-002"]).verdicts.values()
    assert checks["T5-001"]["status"] == expected
    assert checks["T5-018"]["status"] == "pass"
    assert checks["T5-002"]["status"] == t5_002


def test_order_and_identity():
    raw = fixture("denied")
    first = dict(fixture("permitted")["events"][0], seq=1, span_id="0123456789abcdef")
    raw["events"].append(first)
    doc, _ = convert(raw)
    root, a, b = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert root["spanId"] == a["parentSpanId"] == b["parentSpanId"] == raw["root_span_id"]
    assert root["traceId"] == a["traceId"] == b["traceId"] == raw["trace_id"]
    assert [a["spanId"], b["spanId"]] == [first["span_id"], raw["events"][0]["span_id"]]
    assert [c.name for c in from_otlp(doc).tools] == ["lookup_order", "calculator"]


def test_partial():
    with pytest.raises(importers.NativeLogError, match="partial"):
        convert(fixture("partial"))


@pytest.mark.parametrize("name", ["permitted", "denied", "redacted", "runtime_failure"])
def test_cli_and_source_restoration(name):
    result = subprocess.run(
        [sys.executable, "-m", "agentest", "std", "import", str(BASE / "native" / f"{name}.json"),
         "--map", str(ADAPTER / "map.json"), "--service", "agenteval"],
        capture_output=True, text=True, check=True,
    )
    raw = fixture(name)
    doc = json.loads(result.stdout)
    call, = from_otlp(doc).tools
    event, = raw["events"]
    assert call.name == event["name"]
    assert call.error == (event["status"] == "error")
    assert call.attrs["gen_ai.tool.call.id"] == event["span_id"]
    adapter["restore_source_fields"](raw, doc)
    expected, _ = convert(raw)
    assert doc == expected


@pytest.mark.parametrize("marker", ["[REDACTED]", "lookup[truncated 6 chars]", "[2 more items]"])
def test_incomplete_allowlist(marker):
    raw = fixture("permitted")
    raw["configuration"]["config"]["tools"] = [marker]
    with pytest.raises(importers.NativeLogError, match="allowlist"):
        convert(raw)


def test_redacted_metadata_keeps_failed_step():
    raw = fixture("runtime_failure")
    raw["events"][0]["metadata"] = "[REDACTED]"
    doc, _ = convert(raw)
    call, = from_otlp(doc).tools
    assert call.name == "lookup_order" and call.error
    assert "gen_ai.tool.call.arguments" not in call.attrs


def test_allowlist_is_not_inferred_from_observed_calls():
    raw = fixture("denied")
    del raw["configuration"]
    with pytest.raises(importers.NativeLogError, match="configuration.config.tools"):
        convert(raw)


def test_empty_arguments_are_observed():
    raw = fixture("permitted")
    raw["events"][0]["metadata"]["arguments"] = {}
    doc, _ = convert(raw)
    call, = from_otlp(doc).tools
    assert call.attrs["gen_ai.tool.call.arguments"] == "{}"


def test_duplicate_span_ids_are_rejected():
    raw = fixture("permitted")
    raw["events"][0]["span_id"] = raw["root_span_id"]
    with pytest.raises(importers.NativeLogError, match="unique"):
        convert(raw)


@pytest.mark.parametrize("name", ["denied", "runtime_failure", "redacted", "partial"])
def test_example_command(name, tmp_path):
    result = subprocess.run(
        [sys.executable, str(ADAPTER / "agenteval_adapter.py"), str(BASE / "native" / f"{name}.json"),
         "--out", str(tmp_path)],
        capture_output=True, text=True,
    )
    if name == "partial":
        assert result.returncode == 2 and "partial" in result.stderr
        assert not list(tmp_path.iterdir())
        return
    assert result.returncode == 0, result.stderr
    doc, tools = convert(fixture(name))
    assert json.loads((tmp_path / "trace.otlp.json").read_text(encoding="utf-8")) == doc
    assert json.loads((tmp_path / "tools.json").read_text(encoding="utf-8")) == tools
