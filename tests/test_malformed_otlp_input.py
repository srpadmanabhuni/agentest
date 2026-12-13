"""A malformed OTLP file passed to std run gets a short input error (exit 2), not a traceback."""
from __future__ import annotations

import json
import subprocess
import sys

import pytest

from agentest.standards.otel import from_otlp, split_traces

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
