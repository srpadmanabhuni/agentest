"""Native identity and tool evidence survive the Episode to OTLP conversion."""

from agentest.standards.episode import Episode
from agentest.standards.otel import from_otlp, to_otlp


def test_source_ids_and_denial_survive_serialization():
    ep = Episode(agent="desk", probe="q", trace_id="1" * 32, root_span_id="2" * 16)
    ep.add_tool("lookup", call_id="request-1", span_id="3" * 16, error=True,
                error_type="guard_denied", arguments_missing=True)
    doc = to_otlp(ep, "desk")
    root, tool = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert root["traceId"] == tool["traceId"] == ep.trace_id
    assert root["spanId"] == tool["parentSpanId"] == ep.root_span_id
    assert tool["spanId"] == "3" * 16
    assert tool["status"]["code"] == 2
    call, = from_otlp(doc).tools
    assert call.error and call.attrs["error.type"] == "guard_denied"
    assert call.attrs["gen_ai.tool.call.id"] == "request-1"
    assert "gen_ai.tool.call.arguments" not in call.attrs


def test_default_ids_errors_and_empty_arguments_are_unchanged():
    ep = Episode(agent="desk", probe="q")
    ep.add_tool("lookup", error=True)
    ep.add_tool("lookup", arguments={})
    doc = to_otlp(ep, "desk")
    assert doc == to_otlp(ep, "desk")
    root, first, second = doc["resourceSpans"][0]["scopeSpans"][0]["spans"]
    assert len(root["traceId"]) == 32
    assert len({span["spanId"] for span in (root, first, second)}) == 3
    failed, succeeded = from_otlp(doc).tools
    assert failed.attrs["error.type"] == "tool_error"
    assert "error.type" not in succeeded.attrs
    assert failed.attrs["gen_ai.tool.call.arguments"] == succeeded.attrs["gen_ai.tool.call.arguments"] == "{}"
