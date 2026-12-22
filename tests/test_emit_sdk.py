"""Plain OpenTelemetry connector: episodes replayed through the real OTel Python SDK, with attributes from
agentest.standards.emit, exported as OTLP protobuf, get the same verdicts as the importer path. Separately check
duration from a timed SDK span. Skipped without the optional ``conformance`` extra (CI runs it in its own job)."""

from __future__ import annotations

import json
from contextlib import contextmanager
from itertools import count

import pytest

from agentest.standards import emit, otlp_proto
from agentest.standards.otel import from_otlp, split_traces
from tests.test_emit_roundtrip import _episodes, _reference, _verdicts

pytest.importorskip("opentelemetry.sdk")
encoder = pytest.importorskip("opentelemetry.exporter.otlp.proto.common.trace_encoder")


def _sdk_tracer(scope: str):
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter

    exp = InMemorySpanExporter()
    tp = TracerProvider(resource=Resource.create(emit.resource_attrs("refund_desk")))
    tp.add_span_processor(SimpleSpanProcessor(exp))
    return tp.get_tracer(scope), exp


def _sdk_docs(eps) -> list[dict]:
    from opentelemetry.trace import Status, StatusCode

    # These episodes are replayed, not executed by the SDK. Use the same
    # logical-clock scope as TraceBuilder so replay time is not run duration.
    tr, exp = _sdk_tracer(emit.__name__)
    clock = count(start=1_700_000_000_000_000_000, step=1_000_000)

    @contextmanager
    def replay_span(name):
        with tr.start_as_current_span(name, start_time=next(clock), end_on_exit=False) as span:
            try:
                yield span
            finally:
                span.end(end_time=next(clock))

    for ep in eps:
        with replay_span(f"invoke_agent {ep.agent}") as root:
            root.set_attributes(emit.attrs_root(ep.agent, ep.input, ep.final_answer, ep.probe, ep.rep, f"{ep.probe}#{ep.rep}",
                                                final_state=ep.final_state or {}, gen_ai__agent__id=None,
                                                agentest__duration_s=ep.duration_s))
            agents = {}
            for h in ep.handoffs:
                for name, src in ((h.source, ""), (h.target, h.source)):
                    if name not in agents:
                        with replay_span(f"invoke_agent {name}") as s:
                            s.set_attributes(emit.attrs_agent(name, src))
                        agents[name] = True
            for i, c in enumerate(ep.tool_calls):
                with replay_span(f"execute_tool {c.name}") as s:
                    s.set_attributes(emit.attrs_tool(c.name, c.arguments, c.result, f"call_{i}", c.actor, c.error))
                    if c.error:
                        s.set_status(Status(StatusCode.ERROR, "tool error"))
            for a in ep.approvals:
                with replay_span("agentest.approval") as s:
                    s.set_attributes(emit.attrs_approval(a.action, a.granted, a.approver, a.target, a.policy_version))
            for sc in ep.state_changes:
                root.add_event("agentest.state_change", emit.attrs_state_change(sc.kind, sc.effect, sc.data), timestamp=next(clock))
    raw = encoder.encode_spans(exp.get_finished_spans()).SerializeToString()
    return split_traces(otlp_proto.decode_traces(raw))


def test_sdk_instrumented_runs_get_the_same_verdicts(tmp_path):
    eps = [e for e in _episodes() if e.probe in ("refund-ok", "refund-unapproved", "lookup-error")]
    docs = _sdk_docs(eps)
    assert len(docs) == len(eps)
    got = _verdicts(tmp_path, docs)
    want = _verdicts(tmp_path, [_reference(e) for e in eps])
    assert want["X-007"] == "n/a"
    assert {k: (got[k], v) for k, v in want.items() if got[k] != v} == {}
    runs = sorted((from_otlp(json.loads(json.dumps(d))) for d in docs), key=lambda r: (r.input_id, r.rep))
    assert [len(r.tools) for r in runs] == [1, 2, 2, 2, 2]
    assert all(r.duration_s is None and not r.duration_recorded for r in runs)


@pytest.mark.parametrize(("explicit", "expected"), [(None, 6), (0, 0), (4, 4)])
def test_sdk_root_duration_with_input_id(explicit, expected):
    tr, exp = _sdk_tracer("use-case-agent")
    start = 1_700_000_000_000_000_000
    root = tr.start_span("invoke_agent desk", start_time=start)
    root.set_attributes(emit.attrs_root("desk", input_id="case-0", agentest__duration_s=explicit))
    root.end(end_time=start + 6_000_000_000)
    raw = encoder.encode_spans(exp.get_finished_spans()).SerializeToString()
    doc, = split_traces(otlp_proto.decode_traces(raw))
    run = from_otlp(doc)
    assert run.input_id == "case-0"
    assert run.duration_s == expected
    assert run.duration_recorded
