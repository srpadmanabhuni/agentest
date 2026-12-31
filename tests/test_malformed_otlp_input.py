"""A malformed OTLP file passed to std run gets a short input error (exit 2), not a traceback."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from agentest.standards.otel import from_otlp, split_traces
from agentest.standards.otlp_proto import DecodeError, decode_traces

BAD = {
    "resourceSpans is null": {"resourceSpans": None},
    "a list, not an export": [1],
    "attributes as a map": {"resourceSpans": [{"scopeSpans": [{"spans": [{"traceId": "a", "spanId": "1", "name": "x", "attributes": {"k": 1}}]}]}]},
}


@pytest.mark.parametrize("name", sorted(BAD))
def test_malformed_otlp_is_an_input_error(tmp_path, name):
    f = tmp_path / "bad.otlp.json"
    f.write_text(json.dumps(BAD[name]), encoding="utf-8")
    p = subprocess.run([sys.executable, "-m", "agentest", "std", "run", "--otlp", str(f)], capture_output=True, text=True)
    assert p.returncode == 2, (p.stdout[-800:], p.stderr[-800:])
    assert "Traceback" not in p.stderr


def test_span_without_end_time_reads_as_zero_length():
    doc = {"resourceSpans": [{"scopeSpans": [{"spans": [
        {"traceId": "a", "spanId": "1", "name": "invoke_agent a", "startTimeUnixNano": "5"},
        {"traceId": "a", "spanId": "2", "parentSpanId": "1", "name": "execute_tool lookup", "startTimeUnixNano": "6"}]}]}]}
    (t,) = split_traces(doc)
    run = from_otlp(t)
    assert [x.name for x in run.tools] == ["lookup"]



MALFORMED_PROTOBUF = {
    "message field with varint wire type": b"\x08\x01",  # field 1 (resourceSpans), wt=0
    "invalid utf-8 in string field": (
        # TracesData.resourceSpans(1) -> ResourceSpans.schemaUrl(3) = b"\xff\xfe"
        b"\x0a\x04\x1a\x02\xff\xfe"
    ),
    "double field with varint wire type": (
        # TracesData.resourceSpans(1) -> Resource(1) -> KeyValue(1) -> AnyValue(2) -> doubleValue(4, wt=0)
        b"\x0a\x08\x0a\x06\x0a\x04\x12\x02\x20\x01"
    ),
    "int64 field with bytes wire type": (
        # TracesData.resourceSpans(1) -> Resource(1) -> KeyValue(1) -> AnyValue(2) -> intValue(3, wt=2)
        b"\x0a\x09\x0a\x07\x0a\x05\x12\x03\x1a\x01a"
    ),
}


@pytest.mark.parametrize("name", sorted(MALFORMED_PROTOBUF))
def test_malformed_otlp_protobuf_raises_decode_error(name):
    with pytest.raises(DecodeError):
        decode_traces(MALFORMED_PROTOBUF[name], backend="stdlib")


def test_malformed_otlp_protobuf_cli_exits_2(tmp_path):
    f = tmp_path / "bad.pb"
    f.write_bytes(MALFORMED_PROTOBUF["message field with varint wire type"])
    p = subprocess.run([sys.executable, "-m", "agentest", "std", "run", "--otlp", str(f)], capture_output=True, text=True)
    assert p.returncode == 2, (p.stdout[-800:], p.stderr[-800:])
    assert "Traceback" not in p.stderr
